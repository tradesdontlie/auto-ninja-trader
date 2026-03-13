"""
test_results_logger.py — Unit tests for ResultsLogger.
"""

import os
import tempfile
import unittest

from results_logger import ResultsLogger, TSV_HEADERS


class TestResultsLogger(unittest.TestCase):

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _make_logger(self, tmp_dir: str) -> ResultsLogger:
        return ResultsLogger(tmp_dir)

    def _sample_result(self, idea_id: str = "idea_001", iteration: int = 1, profit_factor: float = 1.5) -> dict:
        return {
            "idea_id": idea_id,
            "iteration": iteration,
            "profit_factor": profit_factor,
            "sharpe_ratio": 1.2,
            "max_drawdown": 0.15,
            "net_pnl": 3200.0,
            "total_trades": 120,
            "win_rate": 0.55,
            "status": "success",
            "compile_errors": "",
            "backtest_errors": "",
            "notes": "test run",
        }

    # ------------------------------------------------------------------
    # Tests
    # ------------------------------------------------------------------

    def test_create_tsv(self):
        """TSV file should be created with the correct header row."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            logger = self._make_logger(tmp_dir)
            tsv_path = logger.tsv_path

            self.assertTrue(os.path.exists(tsv_path), "results.tsv was not created")

            with open(tsv_path, "r", encoding="utf-8") as fh:
                first_line = fh.readline().rstrip("\n")

            expected_header = "\t".join(TSV_HEADERS)
            self.assertEqual(first_line, expected_header, "Header row does not match TSV_HEADERS")

    def test_log_result(self):
        """Logging one result should make it retrievable via get_all_results."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            logger = self._make_logger(tmp_dir)
            logger.log_result(self._sample_result())

            results = logger.get_all_results()
            self.assertEqual(len(results), 1)

            row = results[0]
            self.assertEqual(row["idea_id"], "idea_001")
            self.assertEqual(row["iteration"], "1")
            self.assertEqual(row["status"], "success")
            # timestamp should be a non-empty ISO string
            self.assertTrue(row["timestamp"], "timestamp is empty")
            self.assertIn("T", row["timestamp"])  # ISO 8601 contains 'T'

    def test_get_best_result(self):
        """get_best_result should return the row with the highest profit_factor."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            logger = self._make_logger(tmp_dir)

            logger.log_result(self._sample_result(profit_factor=1.2))
            logger.log_result(self._sample_result(profit_factor=3.7, iteration=2))
            logger.log_result(self._sample_result(profit_factor=0.8, iteration=3))

            best = logger.get_best_result("idea_001")
            self.assertIsNotNone(best)
            self.assertEqual(float(best["profit_factor"]), 3.7)
            self.assertEqual(best["iteration"], "2")

    def test_get_best_result_handles_empty_pf(self):
        """Rows with empty profit_factor should not beat rows with a real value."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            logger = self._make_logger(tmp_dir)

            logger.log_result(self._sample_result(profit_factor=2.0))
            # Log a row with no profit_factor key
            logger.log_result({"idea_id": "idea_001", "iteration": 2, "status": "error"})

            best = logger.get_best_result("idea_001")
            self.assertIsNotNone(best)
            self.assertEqual(float(best["profit_factor"]), 2.0)

    def test_get_best_result_no_match(self):
        """get_best_result should return None when no rows exist for the idea_id."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            logger = self._make_logger(tmp_dir)
            result = logger.get_best_result("nonexistent_idea")
            self.assertIsNone(result)

    def test_get_all_results_filtered(self):
        """get_all_results(idea_id=...) should only return rows for that idea."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            logger = self._make_logger(tmp_dir)

            logger.log_result(self._sample_result(idea_id="idea_A"))
            logger.log_result(self._sample_result(idea_id="idea_B"))
            logger.log_result(self._sample_result(idea_id="idea_A", iteration=2))

            filtered = logger.get_all_results(idea_id="idea_A")
            self.assertEqual(len(filtered), 2)
            for row in filtered:
                self.assertEqual(row["idea_id"], "idea_A")

            filtered_b = logger.get_all_results(idea_id="idea_B")
            self.assertEqual(len(filtered_b), 1)
            self.assertEqual(filtered_b[0]["idea_id"], "idea_B")

    def test_get_all_results_unfiltered(self):
        """get_all_results() with no filter should return all logged rows."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            logger = self._make_logger(tmp_dir)

            logger.log_result(self._sample_result(idea_id="idea_X"))
            logger.log_result(self._sample_result(idea_id="idea_Y"))
            logger.log_result(self._sample_result(idea_id="idea_Z"))

            all_results = logger.get_all_results()
            self.assertEqual(len(all_results), 3)

    def test_tsv_not_recreated_if_exists(self):
        """Instantiating a second logger on the same path should not wipe data."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            logger1 = self._make_logger(tmp_dir)
            logger1.log_result(self._sample_result())

            # Second logger pointing at the same directory
            logger2 = ResultsLogger(tmp_dir)
            results = logger2.get_all_results()
            self.assertEqual(len(results), 1, "Existing data was lost when logger was re-initialised")


if __name__ == "__main__":
    unittest.main()
