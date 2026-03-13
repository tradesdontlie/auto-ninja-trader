"""
results_logger.py — TSV-based results logging for the auto-research trading loop.
"""

import csv
import os
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


TSV_HEADERS = [
    "timestamp",
    "idea_id",
    "iteration",
    "profit_factor",
    "sharpe_ratio",
    "max_drawdown",
    "net_pnl",
    "total_trades",
    "win_rate",
    "status",
    "compile_errors",
    "backtest_errors",
    "notes",
]


class ResultsLogger:
    def __init__(self, results_path: str) -> None:
        """
        Initialize the logger.

        Args:
            results_path: Directory (or full path) where results.tsv will be stored.
                          If the string ends with '.tsv' it is used as-is; otherwise
                          results.tsv is appended.
        """
        if results_path.endswith(".tsv"):
            self.tsv_path = results_path
        else:
            self.tsv_path = os.path.join(results_path, "results.tsv")
        self._ensure_tsv_exists()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _ensure_tsv_exists(self) -> None:
        """Create the TSV file with the header row if it does not yet exist."""
        os.makedirs(os.path.dirname(self.tsv_path) or ".", exist_ok=True)
        if not os.path.exists(self.tsv_path):
            with open(self.tsv_path, "w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh, delimiter="\t")
                writer.writerow(TSV_HEADERS)

    def _read_rows(self) -> List[Dict[str, str]]:
        """Return all data rows (excluding header) as a list of dicts."""
        with open(self.tsv_path, "r", newline="", encoding="utf-8") as fh:
            reader = csv.DictReader(fh, delimiter="\t")
            return list(reader)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def log_result(self, result: Dict[str, Any]) -> None:
        """
        Append one result row to the TSV.

        A `timestamp` column is added automatically (ISO 8601 UTC).
        Missing keys default to an empty string.
        """
        timestamp = datetime.now(timezone.utc).isoformat()
        row = [
            timestamp,
            result.get("idea_id", ""),
            result.get("iteration", ""),
            result.get("profit_factor", ""),
            result.get("sharpe_ratio", ""),
            result.get("max_drawdown", ""),
            result.get("net_pnl", ""),
            result.get("total_trades", ""),
            result.get("win_rate", ""),
            result.get("status", ""),
            result.get("compile_errors", ""),
            result.get("backtest_errors", ""),
            result.get("notes", ""),
        ]
        with open(self.tsv_path, "a", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh, delimiter="\t")
            writer.writerow(row)

    def get_best_result(self, idea_id: str) -> Optional[Dict[str, str]]:
        """
        Return the row with the highest profit_factor for the given idea_id.

        Non-numeric profit_factor values (empty strings, 'N/A', etc.) are
        treated as -infinity so they never win unless there is no alternative.

        Returns None if no rows exist for the given idea_id.
        """
        rows = [r for r in self._read_rows() if r.get("idea_id") == idea_id]
        if not rows:
            return None

        def pf_key(row: Dict[str, str]) -> float:
            raw = row.get("profit_factor", "")
            try:
                return float(raw)
            except (ValueError, TypeError):
                return float("-inf")

        return max(rows, key=pf_key)

    def get_all_results(
        self, idea_id: Optional[str] = None
    ) -> List[Dict[str, str]]:
        """
        Return all result rows, optionally filtered to a single idea_id.

        Args:
            idea_id: When provided, only rows matching this id are returned.

        Returns:
            A list of dicts keyed by the TSV column names.
        """
        rows = self._read_rows()
        if idea_id is not None:
            rows = [r for r in rows if r.get("idea_id") == idea_id]
        return rows
