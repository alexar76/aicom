import sqlite3
import unittest
from unittest.mock import patch

import paper
import watch
from signal_rule import features, hit


class RuleTests(unittest.TestCase):
    def test_only_completed_bars_and_disjoint_volume_windows(self):
        btc = [100] * 64 + [100.4, 90]
        alt = [10] * 65 + [30]
        volume = [100] * 60 + [200] * 5 + [0]
        f = features(btc, alt, volume, 64)
        self.assertEqual(f.relative_volume, 2)
        self.assertTrue(f.signal)
        self.assertFalse(features(btc, alt, [0] * 66, 64).signal)
        self.assertTrue(hit(100, 101))
        self.assertTrue(hit(1.1, 1.111))

    def test_paper_positions_replay_and_settle_once(self):
        db = sqlite3.connect(":memory:")
        watch.initialize(db)
        db.execute(
            "INSERT INTO alerts(symbol,entry_ms,observed_ms) VALUES(?,?,?)",
            ("ETHUSDT", 1000000, 1000000),
        )
        with (
            patch.object(paper.time, "time", return_value=1000),
            patch.object(paper, "dex", return_value=(999, "0x1")) as buy,
        ):
            paper.update(db)
            paper.update(db)
        buy.assert_called_once_with(10_000_000, True)
        db.execute(
            "INSERT INTO paper_positions(venue,symbol,signal_ms,quantity,due) VALUES(?,?,?,?,?)",
            ("retired", "ETHUSDT", 1000000, "20", 2000),
        )
        db.execute("INSERT INTO alerts(symbol,entry_ms,observed_ms) "
                   "VALUES('SOLUSDT',5000000,5000000)")
        with (
            patch.object(paper.time, "time", return_value=5000),
            patch.object(paper, "dex", return_value=(10050000, "0x2")) as sell,
        ):
            paper.update(db)
            paper.update(db)
        sell.assert_called_once_with(999, False)
        self.assertEqual(
            dict(db.execute("SELECT venue,proceeds FROM paper_positions")),
            {"retired": None, "uniswap": 10.05},
        )

    def test_alert_deduplication_and_forward_reference_after_receipt(self):
        db = sqlite3.connect(":memory:")
        watch.initialize(db)
        entry = 200 * watch.MINUTE

        def fake_bars(symbol, first, last):
            rows = [
                [0, 100, 100, 100, 100, 0, 0, 100]
                for _ in range((last - first) // watch.MINUTE + 1)
            ]
            if first < entry:
                if symbol == "BTCUSDT":
                    rows[-1][4] = 100.4
                for row in rows[-5:]:
                    row[7] = 200
            else:
                self.assertEqual(first, entry + watch.MINUTE)
                for j, row in enumerate(rows):
                    row[4] = 101 + j
            return rows

        with patch.object(watch, "bars", fake_bars), patch.object(watch, "ALTS", ["SOLUSDT"]):
            with patch.object(watch.time, "time_ns", return_value=(entry + 3000) * 1_000_000):
                watch.observe(db, entry)
                watch.observe(db, entry)
            watch.settle(db, entry + 15 * watch.MINUTE)
            self.assertIsNone(db.execute("SELECT close15 FROM alerts").fetchone()[0])
            watch.settle(db, entry + 61 * watch.MINUTE)
        self.assertEqual(
            db.execute("SELECT entry_open,close15,close30,close60 FROM alerts").fetchall(),
            [(100, 115, 130, 160)],
        )


if __name__ == "__main__":
    unittest.main()
