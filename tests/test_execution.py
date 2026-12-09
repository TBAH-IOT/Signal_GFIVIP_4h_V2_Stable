"""Behavioral fixtures for the important trailing and cost boundaries."""
import unittest
import numpy as np

from engine import plan, FEE


def prices(n=60):
    return np.tile([100., 100.5, 99.5, 100., 1.], (n, 1))


def execute(p):
    # P=100, a=1%: SL96, activation101, trailing gap0.75%.
    return plan(p, 0, .01, 100.5, 0, 0, 0., 12, .04, 0., .01, .0075, 0., False)


class ExecutionTests(unittest.TestCase):
    def test_trailing_uses_only_previous_completed_bar(self):
        p = prices()
        p[0] = [100., 102., 98., 101.8, 1.]
        p[1] = [101.8, 102., 101., 101.2, 1.]
        result = execute(p)
        self.assertEqual(result[1], 2)  # Fill in bar1, recorded at its ending boundary.
        self.assertEqual(result[8], 3)  # trailing
        self.assertAlmostEqual(result[2], 102 * (1 - .0075))

    def test_gap_fills_at_open_instead_of_stop(self):
        p = prices()
        p[0] = [100., 102., 99., 101.7, 1.]
        p[1] = [100., 100.5, 99.5, 100., 1.]
        result = execute(p)
        self.assertEqual(result[1], 1)
        self.assertEqual(result[8], 3)
        self.assertEqual(result[2], 100.)
        basis = 500 / (1 + FEE)
        self.assertAlmostEqual(result[7], -basis * 2 * FEE)

    def test_initial_stop_is_active_in_entry_bar(self):
        p = prices()
        p[0] = [100., 100.5, 95., 96., 1.]
        result = execute(p)
        self.assertEqual(result[1], 1)
        self.assertEqual(result[8], 1)  # initial stop
        self.assertEqual(result[2], 96.)

    def test_close_after_48_five_minute_bars(self):
        p = prices()
        p[48] = [101., 102., 95., 99., 1.]
        result = execute(p)
        self.assertEqual(result[1], 48)
        self.assertEqual(result[8], 0)  # time exit before handling the next bar's range
        self.assertEqual(result[2], 101.)
        basis = 500 / (1 + FEE)
        self.assertAlmostEqual(result[7], basis * (.01 - 2 * FEE))


if __name__ == '__main__':
    unittest.main()
