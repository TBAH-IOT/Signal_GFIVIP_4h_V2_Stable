"""Guard the requested May1 account scope and gross-WR/net-risk conventions."""
import unittest
import numpy as np
import pandas as pd
import run_backtest as runner


class ReportingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result, cls.daily, cls.trades = runner.calculate()
        cls.closed = cls.trades[cls.trades.reason != 'open']

    def test_fresh_account_from_may1_with_warmup_only(self):
        start = int(pd.Timestamp('2026-05-01', tz='UTC').timestamp() * 1000)
        self.assertEqual(self.result['start_date'], '2026-05-01')
        self.assertTrue(self.trades.entry_ms.ge(start).all())
        m, _, timeline, _, history = runner.load_market()
        self.assertEqual(int(timeline[0]), start)
        for d in history.values():
            self.assertEqual(int(d.timestamp_ms.lt(start).sum()), 689)
        self.assertEqual(m['start_ms'], start)

    def test_winrate_is_before_costs(self):
        basis = 500 / 1.0005
        gross = basis * (self.closed.exit_price / self.closed.entry_price - 1)
        wins = int((gross > 1e-9).sum())
        self.assertEqual(self.result['gross_wins'], wins)
        self.assertAlmostEqual(self.result['winrate_before_cost_pct'], wins / len(gross) * 100)
        self.assertGreater(wins, int(self.closed.net_pnl.gt(0).sum()))

    def test_pnl_is_after_both_cost_legs(self):
        basis = 500 / 1.0005
        gross = basis * (self.closed.exit_price / self.closed.entry_price - 1)
        net = gross - basis * .001
        np.testing.assert_allclose(net, self.closed.net_pnl, rtol=0, atol=1e-8)
        self.assertAlmostEqual(self.result['net_pnl_usdt'], float(net.sum()), places=8)
        self.assertAlmostEqual(self.result['pnl_after_cost_pct'], float(net.sum()) / 100, places=8)

    def test_drawdown_uses_only_completed_local_days_and_net_nav(self):
        nav = self.daily.equity.to_numpy()
        peak = np.maximum.accumulate(np.r_[10000., nav])[1:]
        self.assertAlmostEqual(self.result['max_dd_eod_pct'], float((nav / peak - 1).min() * 100), places=10)
        asof = pd.to_datetime(self.result['data_asof_ms'], unit='ms', utc=True).tz_convert('Asia/Bangkok')
        self.assertLess(pd.Timestamp(self.daily.local_date.iloc[-1]), asof.tz_localize(None).normalize())
        self.assertEqual(self.result['last_complete_date'], self.daily.local_date.iloc[-1])
        self.assertAlmostEqual(self.result['ending_equity_usdt'], 10000 + self.result['net_pnl_eod_usdt'] + float(self.daily.floating_pnl.iloc[-1]), places=8)


if __name__ == '__main__':
    unittest.main()
