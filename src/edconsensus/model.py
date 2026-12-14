"""Concave welfare dispatch with a shared scalar balance multiplier."""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass, replace
from importlib.resources import files

MODES = ("analytical", "reference", "physical")
WINDOWS = {1: 300, 2: 800, 3: 300, 4: 1000}
DT = 0.02


@dataclass(frozen=True)
class Agent:
    """Quadratic generator cost or flexible demand benefit, without constants."""

    id: int
    kind: str
    linear: float
    quadratic: float
    initial_mw: float
    low: float = -math.inf
    high: float = math.inf

    def __post_init__(self):
        if type(self.id) is not int or self.id < 1 or self.kind not in ("G", "D"):
            raise ValueError("Agent needs a positive integer ID and kind G or D")
        if not all(math.isfinite(x) for x in (self.linear, self.quadratic, self.initial_mw)):
            raise ValueError("Non-finite coefficient or initial power")
        if self.sign * self.quadratic <= 0:
            raise ValueError("Costs must be convex and benefits concave")
        if not self.low <= self.initial_mw <= self.high:
            raise ValueError("Initial power outside limits")

    @property
    def sign(self):
        return 1 if self.kind == "G" else -1

    def marginal(self, power):
        return self.linear + 2 * self.quadratic * power

    def respond(self, price):
        raw = (price - self.linear) / (2 * self.quadratic)
        return min(self.high, max(self.low, raw))


@dataclass(frozen=True)
class Network:
    """Ordered one-based IDs, undirected links, one leader of each kind."""

    agents: tuple[Agent, ...]
    edges: tuple[tuple[int, int], ...]
    leaders: tuple[int, int] = (1, 11)

    def __post_init__(self):
        ids = tuple(a.id for a in self.agents)
        if ids != tuple(range(1, len(ids) + 1)):
            raise ValueError("Agent IDs must be consecutive, starting at 1")
        if len(self.leaders) != 2 or any(type(i) is not int or i not in ids for i in self.leaders):
            raise ValueError("Expected two leader IDs in the network")
        if {self.agents[i-1].kind for i in self.leaders} != {"G", "D"}:
            raise ValueError("Select one generator and one load as leaders")
        seen = set()
        for u, v in self.edges:
            key = (min(u, v), max(u, v))
            if type(u) is not int or type(v) is not int or u not in ids or v not in ids or u == v or key in seen:
                raise ValueError(f"Invalid or duplicate undirected edge: {u}, {v}")
            seen.add(key)
        self.neighbors()

    def neighbors(self, offline=()):
        """Zero-based adjacency lists. An offline device has no neighbors."""
        missing = set(offline)
        active = {a.id for a in self.agents} - missing
        if not missing <= {a.id for a in self.agents} or missing.intersection(self.leaders):
            raise ValueError("Offline IDs must be present and cannot include a leader")
        links = [[] for _ in self.agents]
        for u, v in self.edges:
            if u in active and v in active:
                links[u - 1].append(v - 1)
                links[v - 1].append(u - 1)
        pending = [self.leaders[0] - 1]
        reached = set()
        while pending:
            i = pending.pop()
            if i not in reached:
                reached.add(i)
                pending.extend(links[i])
        if len(reached) != len(active):
            raise ValueError("Active communication graph is disconnected")
        return tuple(tuple(sorted(row)) for row in links)


def _records(filename):
    data = files("edconsensus").joinpath("data").joinpath(filename)
    with data.open("r", encoding="utf-8") as source:
        yield from csv.DictReader(source)


def benchmark(case: int = 1, mode: str = "analytical") -> Network:
    """Build one of the four 29-agent cases using the supplied numeric tables."""
    if type(case) is not int or case not in WINDOWS or mode not in MODES:
        raise ValueError("Expected a case from 1 to 4 and a supported mode")
    agents = []
    for r in _records("agents.csv"):
        p0 = float(r["initial_mw"])
        a = Agent(int(r["id"]), r["kind"], float(r["linear"]), float(r["quadratic"]), p0)
        if mode != "analytical":
            a = replace(a, low=0.0 if mode == "physical" else -2.5 * p0, high=2.5 * p0)
        if case == 3 and a.id in (2, 11):
            a = replace(a, low=100.0 if a.id == 2 else 50.0)
        agents.append(a)
    edges = tuple((int(e["u"]), int(e["v"])) for e in _records("edges.csv")
                  if case != 2 or int(e["topology2"]))
    return Network(tuple(agents), edges)


@dataclass(frozen=True)
class Optimum:
    price: float
    powers: tuple[float, ...]
    mismatch_mw: float
    welfare: float


def imbalance(agents, powers):
    """Demand minus generation, in MW."""
    return math.fsum(-a.sign * p for a, p in zip(agents, powers, strict=True))


def economic_dispatch(agents) -> Optimum:
    """Central comparison via monotone scalar bisection. No communication graph."""
    agents = tuple(agents)
    if not agents or {a.kind for a in agents} != {"G", "D"}:
        raise ValueError("At least one active generator and load are required")
    if len(set(a.id for a in agents)) != len(agents):
        raise ValueError("Duplicate agent IDs")
    lower = math.fsum(a.low if a.sign == 1 else -a.high for a in agents)
    upper = math.fsum(a.high if a.sign == 1 else -a.low for a in agents)
    if lower > 0 or upper < 0:
        raise ValueError("Infeasible aggregate power bounds")

    def evaluate(price):
        p = tuple(a.respond(price) for a in agents)
        return imbalance(agents, p), p

    left, right = -1.0, 1.0
    for _ in range(1023):
        if evaluate(left)[0] >= 0 and evaluate(right)[0] <= 0:
            break
        left *= 2
        right *= 2
    else:
        raise ArithmeticError("Could not bracket the clearing price")
    for _ in range(160):
        mid = left / 2 + right / 2
        diff, powers = evaluate(mid)
        if diff == 0 or mid in (left, right):
            break
        if diff > 0:
            left = mid
        else:
            right = mid
    if not math.isfinite(diff) or abs(diff) > 1e-8:
        raise ArithmeticError("Central balance did not reach 1e-8 MW precision")
    welfare = math.fsum(-a.sign * p * (a.linear + a.quadratic * p)
                        for a, p in zip(agents, powers))
    return Optimum(mid, powers, diff, welfare)
