import os
import sys
import time
import json
import shutil
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional

from results_logger import ResultsLogger
from context7_client import Context7Client
from nt8_bridge_wrapper import NT8BridgeWrapper, BacktestResult
from strategy_generator import StrategyGenerator


class AutoResearch:
    """Main auto-research harness for trading strategies."""

    def __init__(self, config_file: str):
        with open(config_file, 'r') as f:
            config = json.load(f)

        self.config = config
        self.logger = ResultsLogger(config["paths"]["resultsPath"])
        self.context7 = Context7Client()
        self.nt8_bridge = NT8BridgeWrapper(
            nt8_bridge_path=config["paths"]["nt8BridgePath"]
        )
        self.generator = StrategyGenerator(
            template_path=os.path.join(config["paths"]["strategiesPath"], "templates", "base_strategy.cs"),
            output_dir=config["paths"]["strategiesPath"]
        )

        self.start_time = time.time()
        self.consecutive_failures = 0

    def pick_next_idea(self, exclude: set = None) -> Optional[Dict[str, Any]]:
        """Pick the next unprocessed idea from the ideas directory."""
        exclude = exclude or set()
        ideas_path = Path(self.config["paths"]["ideasPath"])
        if not ideas_path.exists():
            return None

        for md_file in sorted(ideas_path.glob("*.md")):
            idea_id = md_file.stem
            if idea_id in exclude:
                continue
            # Skip already-promising ideas
            best = self.logger.get_best_result(idea_id)
            if best and best.get("status") == "promising":
                continue

            with open(md_file, 'r') as f:
                content = f.read()

            return {"id": idea_id, "content": content, "file": str(md_file)}

        return None

    def query_best_practices(self, idea_content: str) -> str:
        """Query Context7 for relevant best practices based on idea content."""
        queries = self._extract_queries_from_idea(idea_content)
        results = self.context7.batch_query(queries)
        return "\n\n".join(results)

    def _extract_queries_from_idea(self, idea_content: str) -> List[str]:
        """Extract Context7 query terms from idea content."""
        queries = ["NinjaTrader strategy best practices"]
        content_lower = idea_content.lower()

        if "mean reversion" in content_lower:
            queries.append("mean reversion trading strategy patterns")
        if "breakout" in content_lower:
            queries.append("breakout trading strategy patterns")
        if "trend" in content_lower:
            queries.append("trend following strategy best practices")
        if "momentum" in content_lower:
            queries.append("momentum trading indicators")
        if "rsi" in content_lower:
            queries.append("RSI trading strategy NinjaTrader")
        if "atr" in content_lower:
            queries.append("ATR stop loss conventions NinjaTrader")

        return queries

    def generate_strategy(self, idea: Dict[str, Any], best_practices: str) -> str:
        """Generate initial strategy from idea and best practices."""
        modifications = {
            "description": f"Auto-generated from idea: {idea['id']}",
            "parameters": {}
        }
        return self.generator.generate_from_template(idea["id"], modifications)

    def run_experiments(self, idea: Dict[str, Any], strategy_file: str) -> Dict[str, Any]:
        """Run iterative experiments for an idea."""
        max_iterations = self.config["iteration"]["maxIterationsPerIdea"]
        max_hours = self.config["timeouts"]["maxContinuousRunHours"]

        for iteration in range(1, max_iterations + 1):
            # Check time budget
            elapsed_hours = (time.time() - self.start_time) / 3600
            if elapsed_hours > max_hours:
                return {"status": "timeout", "iteration": iteration}

            # Run backtest
            result = self.nt8_bridge.run_backtest(strategy_file)

            if result is None:
                self.logger.log_result({
                    "idea_id": idea["id"],
                    "iteration": iteration,
                    "status": "backtest_failed",
                    "backtest_errors": self.nt8_bridge.last_error or "No result returned"
                })
                self.consecutive_failures += 1

                if self.consecutive_failures >= self.config["iteration"]["consecutiveFailureLimit"]:
                    return {"status": "consecutive_failures", "iteration": iteration}
                continue

            # Reset failure counter on successful backtest
            self.consecutive_failures = 0

            # Evaluate
            evaluation = self._evaluate_result(result)

            self.logger.log_result({
                "idea_id": idea["id"],
                "iteration": iteration,
                "profit_factor": result.profit_factor,
                "sharpe_ratio": result.sharpe_ratio,
                "max_drawdown": result.max_drawdown,
                "net_pnl": result.net_pnl,
                "total_trades": result.total_trades,
                "win_rate": result.win_rate,
                "status": evaluation["status"],
                "notes": evaluation["notes"]
            })

            if evaluation["status"] == "promising":
                return {"status": "promising", "iteration": iteration, "result": result}

            # Future: LLM analyzes result and modifies strategy for next iteration

        return {"status": "max_iterations", "iteration": max_iterations}

    def _evaluate_result(self, result: BacktestResult) -> Dict[str, Any]:
        """Evaluate backtest result against configured thresholds."""
        pf_threshold = self.config["metrics"]["profitFactorThreshold"]
        sharpe_threshold = self.config["metrics"]["sharpeRatioThreshold"]
        dd_threshold = self.config["metrics"]["maxDrawdownThreshold"]

        if result.profit_factor >= pf_threshold and result.sharpe_ratio >= sharpe_threshold:
            starting_capital = self.config["metrics"].get("startingCapital", 25000)
            if abs(result.max_drawdown) / starting_capital > dd_threshold:
                return {
                    "status": "high_drawdown",
                    "notes": f"PF={result.profit_factor:.2f}, Sharpe={result.sharpe_ratio:.2f}, DD={result.max_drawdown:.0f}"
                }
            return {
                "status": "promising",
                "notes": f"PF={result.profit_factor:.2f}, Sharpe={result.sharpe_ratio:.2f}"
            }

        if result.profit_factor < 1.0:
            return {
                "status": "negative_pf",
                "notes": f"PF={result.profit_factor:.2f} < 1.0"
            }

        return {
            "status": "suboptimal",
            "notes": f"PF={result.profit_factor:.2f}, Sharpe={result.sharpe_ratio:.2f}"
        }

    def run(self) -> None:
        """Main research loop — processes one idea at a time."""
        print(f"Auto-research started at {datetime.now().isoformat()}")
        processed = set()

        while True:
            idea = self.pick_next_idea(exclude=processed)
            if not idea:
                print("No more ideas to process.")
                break

            print(f"\n{'='*50}")
            print(f"Processing idea: {idea['id']}")
            print(f"{'='*50}")

            # Query best practices
            print("Querying Context7 for best practices...")
            best_practices = self.query_best_practices(idea["content"])

            # Generate initial strategy
            print("Generating initial strategy...")
            strategy_file = self.generate_strategy(idea, best_practices)

            # Run experiments
            print("Running experiments...")
            outcome = self.run_experiments(idea, strategy_file)

            processed.add(idea["id"])
            print(f"\nIdea '{idea['id']}' outcome: {outcome['status']}")

            if outcome["status"] == "promising":
                print("  -> Promoted to promising!")
                promising_dir = Path(self.config["paths"]["strategiesPath"]) / "promising"
                promising_dir.mkdir(exist_ok=True)
                shutil.copy(strategy_file, promising_dir)

        print(f"\nAuto-research completed at {datetime.now().isoformat()}")


if __name__ == "__main__":
    config_file = os.path.join(os.path.dirname(__file__), "config", "research_config.json")
    research = AutoResearch(config_file)
    research.run()
