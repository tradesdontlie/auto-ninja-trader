import subprocess
import json
import os
import time
from pathlib import Path
from typing import Dict, Any, Optional
from dataclasses import dataclass


@dataclass
class BacktestResult:
    profit_factor: float
    sharpe_ratio: float
    max_drawdown: float
    net_pnl: float
    total_trades: int
    win_rate: float
    gross_profit: float
    gross_loss: float
    raw_data: Dict[str, Any]


class NT8BridgeWrapper:
    """Wrapper for NT8Bridge backtest automation."""

    def __init__(self, nt8_bridge_path: str):
        """
        Args:
            nt8_bridge_path: Path to NT8Bridge directory
        """
        self.nt8_bridge_path = Path(nt8_bridge_path)
        self.run_backtest_script = self.nt8_bridge_path / "run_backtest.py"
        self.results_dir = self.nt8_bridge_path / "Results"
        self.last_error = None

    def run_backtest(self, strategy_file: str, timeout_seconds: int = 300) -> Optional[BacktestResult]:
        """
        Run a backtest via NT8Bridge's run_backtest.py.

        Args:
            strategy_file: Absolute path to the .cs strategy file
            timeout_seconds: Maximum time to wait for backtest

        Returns:
            BacktestResult or None if failed
        """
        strategy_path = Path(strategy_file)
        if not strategy_path.exists():
            return None

        # Capture result files before running (to find new ones after)
        existing_results = set(self.results_dir.glob("*.json")) if self.results_dir.exists() else set()

        try:
            result = subprocess.run(
                ["python", str(self.run_backtest_script), str(strategy_path)],
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
                cwd=str(self.nt8_bridge_path)
            )

            if result.returncode != 0:
                self.last_error = result.stderr or result.stdout
                return None

        except subprocess.TimeoutExpired:
            self.last_error = "Backtest timed out"
            return None
        except FileNotFoundError:
            self.last_error = f"Script not found: {self.run_backtest_script}"
            return None

        # Find newly created result file
        result_file = self._find_new_result(existing_results)
        if not result_file:
            # Fallback: find latest result
            result_file = self._find_latest_result()
        if not result_file:
            return None

        try:
            with open(result_file, 'r') as f:
                raw_data = json.load(f)
            return self._parse_result(raw_data)
        except (json.JSONDecodeError, KeyError, TypeError):
            return None

    def _find_new_result(self, existing: set) -> Optional[Path]:
        """Find result files that didn't exist before the backtest."""
        if not self.results_dir.exists():
            return None
        current = set(self.results_dir.glob("*.json"))
        new_files = current - existing
        if not new_files:
            return None
        return max(new_files, key=lambda p: p.stat().st_mtime)

    def _find_latest_result(self) -> Optional[Path]:
        """Find the most recent result JSON file."""
        if not self.results_dir.exists():
            return None
        result_files = list(self.results_dir.glob("*.json"))
        if not result_files:
            return None
        return max(result_files, key=lambda p: p.stat().st_mtime)

    def _parse_result(self, raw_data: Dict[str, Any]) -> BacktestResult:
        """Parse NT8Bridge JSON result into BacktestResult.

        IMPORTANT: NT8Bridge uses PascalCase keys under a "Performance" top-level key.
        """
        perf = raw_data.get("Performance", {})

        return BacktestResult(
            profit_factor=float(perf.get("ProfitFactor", 0)),
            sharpe_ratio=float(perf.get("SharpeRatio", 0)),
            max_drawdown=float(perf.get("MaxDrawdown", 0)),
            net_pnl=float(perf.get("NetProfit", 0)),
            total_trades=int(perf.get("TotalTrades", 0)),
            win_rate=float(perf.get("WinRate", 0)),
            gross_profit=float(perf.get("GrossProfit", 0)),
            gross_loss=float(perf.get("GrossLoss", 0)),
            raw_data=raw_data
        )
