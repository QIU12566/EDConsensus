"""Independent numerical and event checks, including nonconverged windows."""

import math
import unittest
from dataclasses import replace

from edconsensus import Agent, Network, benchmark, economic_dispatch, run_case, simulate, summaries


class OptimumTests(unittest.TestCase):
    def test_closed_form(self):
        units = benchmark().agents
        weight = [a.sign / (2 * a.quadratic) for a in units]
        exact = sum(w * a.linear for w, a in zip(weight, units)) / sum(weight)
        answer = economic_dispatch(units)
        self.assertAlmostEqual(answer.price, exact, places=11)
        self.assertAlmostEqual(answer.price, 9.6229357407895, places=11)
        self.assertAlmostEqual(answer.powers[-1], 19.697332282, places=8)
        self.assertAlmostEqual(answer.mismatch_mw, 0, places=9)
        self.assertEqual(sum(v < 0 for v in answer.powers[:10]), 5)

    def test_signed_vs_nonnegative(self):
        tests = (("reference", 11.640656647026, 783.144000595),
                 ("physical", 10.241916417787, 905.202977534))
        for mode, price, power in tests:
            with self.subTest(mode=mode):
                s = economic_dispatch(benchmark(1, mode).agents)
                self.assertAlmostEqual(s.price, price, places=9)
                self.assertAlmostEqual(sum(s.powers[:10]), power, places=7)
                self.assertAlmostEqual(sum(s.powers[10:]), power, places=7)

    def test_removing_positive_demand_lowers_the_price(self):
        units = benchmark().agents
        self.assertAlmostEqual(economic_dispatch(units[:-1]).price, 9.6041520352543, places=11)
        for mode in ("analytical", "reference", "physical"):
            units = benchmark(4, mode).agents
            self.assertGreater(economic_dispatch(units).price, economic_dispatch(units[:-1]).price)

    def test_two_agents_welfare_and_clipping(self):
        g = Agent(1, "G", 2, 0.5, 1, 0, 10)
        d = Agent(2, "D", 10, -0.5, 1, 0, 10)
        solution = economic_dispatch((g, d))
        self.assertEqual(solution.price, 6)
        self.assertEqual(solution.powers, (4, 4))
        self.assertEqual(solution.welfare, 16)
        constrained = economic_dispatch((replace(g, high=2), d))
        self.assertEqual(constrained.powers, (2, 2))
        self.assertEqual(constrained.price, 8)

    def test_infeasible_shortage(self):
        with self.assertRaisesRegex(ValueError, "Infeasible"):
            economic_dispatch([Agent(1, "G", 1, 1, 1, 0, 2), Agent(2, "D", 2, -1, 4, 3, 8)])

    def test_bad_inputs(self):
        for args in [(1, "G", 1, -1, 1), (1, "D", 1, 0, 1), (1, "G", math.inf, 1, 1),
                     (2, "D", 1, -1, 1, 2, 3), (1, "X", 1, 1, 1)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                Agent(*args)


class NetworkTests(unittest.TestCase):
    def test_topology_difference(self):
        a, b = benchmark(1), benchmark(2)
        self.assertEqual((len(a.edges), len(b.edges)), (43, 33))
        self.assertEqual(set(a.edges) - set(b.edges),
                         {(15,20), (16,17), (17,26), (19,20), (19,21),
                          (19,29), (22,27), (22,28), (23,24), (26,29)})
        self.assertEqual(b.neighbors()[16], (8, 9))

    def test_active_weights_after_exit(self):
        links = benchmark().neighbors([29])
        self.assertEqual(sum(map(len, links)), 78)
        self.assertEqual(links[-1], ())
        self.assertEqual(links[2], (22,))
        self.assertEqual(links[3], (4, 26))
        for row in links[:-1]:
            self.assertNotIn(28, row)
            self.assertAlmostEqual(sum(1 / len(row) for _ in row), 1)

    def test_reject_graph_errors(self):
        n = benchmark()
        for edges in (n.edges + ((10, 1),), n.edges + ((1, 1),), n.edges[2:]):
            with self.assertRaises(ValueError):
                Network(n.agents, edges)
        with self.assertRaises(ValueError):
            replace(n, leaders=(1, 2))

    def test_reject_invalid_run_controls(self):
        for opts in ({"epsilon": 0}, {"epsilon": float("nan")}, {"dt": -0.1},
                     {"outage": (1, 1, 6)}, {"outage": (29, 5, 4)}):
            with self.assertRaises(ValueError):
                simulate(benchmark(), 20, **opts)
        with self.assertRaises(ValueError):
            run_case(5)


class TimeSeriesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = run_case(1)
        cls.dynamic = run_case(4)

    def test_initial_mismatch_and_delayed_power(self):
        a, b = self.base[:2]
        self.assertAlmostEqual(a.mismatch_mw, 573.582, places=8)
        for u, v in zip(a.powers, b.powers):
            self.assertAlmostEqual(u, v, places=10)
        self.assertAlmostEqual(b.prices[0], (a.prices[9]+a.prices[10])/2 + 0.005*a.mismatch_mw)
        self.assertAlmostEqual(b.prices[10], (a.prices[0]+a.prices[11])/2 + 0.005*a.mismatch_mw)
        self.assertAlmostEqual(b.prices[1], (a.prices[12]+a.prices[23])/2)

    def test_exit_and_reentry(self):
        t = self.dynamic
        self.assertEqual(t[:300], self.base[:300])
        self.assertEqual((t[300].time_s, t[600].time_s), (6, 12))
        self.assertTrue(all(not r.active[-1] and r.prices[-1] == r.powers[-1] == 0
                            for r in t[300:600]))
        self.assertAlmostEqual(t[300].mismatch_mw, self.base[300].mismatch_mw-self.base[300].powers[-1])
        self.assertEqual(t[600].powers[-1], 67.92)
        self.assertEqual(t[600].prices[-1], t[0].prices[-1])
        self.assertAlmostEqual(t[301].prices[2], t[300].prices[22])
        self.assertAlmostEqual(t[599].prices[0], 9.60415204, places=5)
        self.assertAlmostEqual(t[-1].prices[0], 9.62293574, places=6)

    def test_offline_zero_excluded_from_consensus(self):
        self.assertLess(self.dynamic[599].spread, 2e-6)
        segments = list(summaries(self.dynamic))
        self.assertEqual([(r["first_step"], r["last_step"], r["active"]) for r in segments],
                         [(0, 299, 29), (300, 599, 28), (600, 1000, 29)])

    def test_minimum_constraints_bind_in_transients(self):
        t = run_case(3)
        self.assertEqual(sum(r.powers[1] == 100 for r in t), 9)
        self.assertEqual(sum(r.powers[10] == 50 for r in t), 43)
        self.assertGreater(t[-1].powers[1], 100)
        self.assertGreater(t[-1].powers[10], 50)

    def test_slow_case_is_not_forced_to_pass(self):
        t = run_case(2, "reference", steps=1600)
        self.assertIsNone(next(summaries(t[:801]))["settled_from_step"])
        self.assertEqual(next(summaries(t))["settled_from_step"], 997)
        self.assertLess(abs(t[-1].mismatch_mw), 0.001)

    def test_physical_bounds_hold_at_every_step(self):
        for case in range(1, 5):
            grid = benchmark(case, "physical")
            for row in run_case(case, "physical"):
                for power, unit in zip(row.powers, grid.agents):
                    self.assertTrue(unit.low <= power <= unit.high)

    def test_gain_sensitivity(self):
        self.assertGreater(abs(run_case(1, epsilon=0.02)[-1].mismatch_mw), 1e20)
        self.assertGreater(abs(run_case(1, epsilon=0.00001)[-1].mismatch_mw), 1)
        self.assertLess(abs(self.base[-1].mismatch_mw), 0.01)

    def test_distribution_is_independent_of_central_target(self):
        from unittest.mock import patch
        optimum = economic_dispatch(benchmark().agents)
        with patch("edconsensus.simulation.economic_dispatch", return_value=replace(optimum, price=999)):
            other = run_case(1, steps=25)
        self.assertEqual(other[-1].target_price, 999)
        self.assertEqual(other[-1].prices, self.base[25].prices)
        self.assertEqual(other[-1].powers, self.base[25].powers)
