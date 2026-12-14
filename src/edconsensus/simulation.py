"""Synchronous consensus with delayed local response and two mismatch inputs."""

from __future__ import annotations

import math
from dataclasses import dataclass
from itertools import groupby

from .model import DT, WINDOWS, Network, benchmark, economic_dispatch


@dataclass(frozen=True)
class Frame:
    k: int
    time_s: float
    generation_mw: float
    demand_mw: float
    mismatch_mw: float
    prices: tuple[float, ...]
    powers: tuple[float, ...]
    active: tuple[bool, ...]
    target_price: float
    mode: str

    @property
    def spread(self):
        values = [v for v, on in zip(self.prices, self.active) if on]
        return max(values) - min(values)

    @property
    def price_error(self):
        return max(abs(v - self.target_price) for v, on in zip(self.prices, self.active) if on)


def simulate(network: Network, steps: int, *, epsilon: float = 0.005, dt: float = DT,
             outage: tuple[int, int, int] | None = None, mode: str = "custom") -> list[Frame]:
    """Return steps+1 samples. outage = (one-based ID, first off step, first back step).

    The central solution is computed for reporting only. It never enters
    the neighbor update, the leader feedback or an agent's power response.
    """
    if type(steps) is not int or steps < 1:
        raise ValueError("steps must be a positive integer")
    for name, x in (("epsilon", epsilon), ("dt", dt)):
        if isinstance(x, bool) or not math.isfinite(x) or x <= 0:
            raise ValueError(f"{name} must be finite and positive")
    agents = network.agents
    states = {}
    states[False] = network.neighbors(), economic_dispatch(agents).price
    if outage is not None:
        if len(outage) != 3 or any(type(v) is not int for v in outage):
            raise ValueError("Expected outage=(ID, first off step, first back step)")
        unit, off, back = outage
        if not 0 < off < back:
            raise ValueError("Outage requires 0 < off < back")
        if off <= steps:
            reduced = network.neighbors([unit])
            target = economic_dispatch(a for a in agents if a.id != unit).price
            states[True] = reduced, target

    powers = tuple(a.initial_mw for a in agents)
    prices = tuple(a.marginal(p) for a, p in zip(agents, powers))
    history = []
    for k in range(steps + 1):
        offline = outage is not None and off <= k < back
        if outage is not None and k in (off, back):
            pos = unit - 1
            a = agents[pos]
            p = 0.0 if offline else a.initial_mw
            lam = 0.0 if offline else a.marginal(p)
            powers = powers[:pos] + (p,) + powers[pos+1:]
            prices = prices[:pos] + (lam,) + prices[pos+1:]
        neighbors, target = states[offline]
        active = tuple(bool(row) for row in neighbors)
        if not all(map(math.isfinite, prices + powers)):
            raise ArithmeticError(f"Non-finite state at step {k}. Check the gain.")
        g = math.fsum(p for p, a in zip(powers, agents) if a.kind == "G")
        d = math.fsum(p for p, a in zip(powers, agents) if a.kind == "D")
        gap = d - g
        history.append(Frame(k, dt * k, g, d, gap, prices, powers, active, target, mode))
        if k == steps:
            break

        # Both right-hand sides use the old state. Only leaders see the global gap.
        powers = tuple(a.respond(v) if on else 0.0
                       for a, v, on in zip(agents, prices, active))
        prices = tuple(
            (math.fsum(prices[j] for j in row) / len(row)
             + (epsilon * gap if a.id in network.leaders else 0.0)) if row else 0.0
            for a, row in zip(agents, neighbors)
        )
    return history


def run_case(case: int, mode: str = "analytical", *, steps: int | None = None,
             epsilon: float = 0.005) -> list[Frame]:
    """Run a benchmark, optionally extending the observation window."""
    network = benchmark(case, mode)
    return simulate(network, WINDOWS[case] if steps is None else steps,
                    epsilon=epsilon, mode=mode,
                    outage=(29, 300, 600) if case == 4 else None)


def summaries(history, *, mw_tol=0.01, price_tol=0.001, hold=10):
    """One row per constant membership segment with a sustained terminal test."""
    if type(hold) is not int or hold < 1 or any(
        not math.isfinite(v) or v < 0 for v in (mw_tol, price_tol)
    ):
        raise ValueError("Invalid tolerances or hold length")
    for active, group in groupby(history, key=lambda step: step.active):
        segment = list(group)
        last = segment[-1]
        start = None
        for row in reversed(segment):
            if (abs(row.mismatch_mw) > mw_tol or row.spread > price_tol
                    or row.price_error > price_tol):
                break
            start = row.k
        if start is not None and last.k - start + 1 < hold:
            start = None
        yield {
            "first_step": segment[0].k, "last_step": last.k, "active": sum(active),
            "central_price": last.target_price,
            "mean_price": math.fsum(x for x, on in zip(last.prices, active) if on) / sum(active),
            "spread": last.spread, "max_price_error": last.price_error,
            "generation_mw": last.generation_mw, "demand_mw": last.demand_mw,
            "mismatch_mw": last.mismatch_mw, "settled_from_step": start,
            "negative_final_powers": sum(p < -1e-9 for p in last.powers),
        }
