"""
CLI entry point for autonomous NT8 backtesting.

Usage:
    python run_backtest.py <strategy_file.cs>        # Full autonomous backtest
    python run_backtest.py --inspect                  # Print NT8 UI tree
    python run_backtest.py --inspect-sa               # Print Strategy Analyzer tree
    python run_backtest.py --compile-only [file.cs]   # Just deploy and compile

Exit code 0 = success, 1 = failure.
On success, prints results JSON path to stdout.
"""

import sys
import os
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from nt8_auto import (
    run_full_backtest,
    inspect_nt8,
    inspect_strategy_analyzer,
    connect_nt8,
    compile_scripts,
    deploy_strategy,
    ensure_addon_deployed,
    load_config,
    RESULTS_DIR
)


def main():
    if len(sys.argv) < 2:
        print("Usage: python run_backtest.py <strategy_file.cs>")
        print("       python run_backtest.py --inspect")
        print("       python run_backtest.py --inspect-sa")
        print("       python run_backtest.py --compile-only [file.cs]")
        sys.exit(1)

    arg = sys.argv[1]

    if arg == "--inspect":
        inspect_nt8()
        sys.exit(0)

    if arg == "--inspect-sa":
        inspect_strategy_analyzer()
        sys.exit(0)

    if arg == "--compile-only":
        ensure_addon_deployed()
        if len(sys.argv) > 2:
            deploy_strategy(os.path.abspath(sys.argv[2]))
        app = connect_nt8()
        ok, errors = compile_scripts(app)
        if ok:
            print("Compile: OK")
        else:
            print(f"\nCOMPILE FAILED: {len(errors)} error(s)")
            for i, err in enumerate(errors, 1):
                print(f"  [{i}] {err.get('file', '?')}:{err.get('line', '?')}:{err.get('column', '?')} "
                      f"[{err.get('code', '')}] {err.get('error', '')}")
        sys.exit(0 if ok else 1)

    # Full backtest mode
    strategy_path = os.path.abspath(arg)
    if not os.path.exists(strategy_path):
        print(f"ERROR: File not found: {strategy_path}")
        sys.exit(1)

    if not strategy_path.endswith(".cs"):
        print(f"ERROR: Expected .cs file: {strategy_path}")
        sys.exit(1)

    result = run_full_backtest(strategy_path)

    # Handle compile error dict
    if isinstance(result, dict) and result.get("status") == "compile_error":
        errors = result.get("errors", [])
        print(f"\nCOMPILE FAILED: {len(errors)} error(s)")
        for i, err in enumerate(errors, 1):
            print(f"  [{i}] {err.get('file', '?')}:{err.get('line', '?')}:{err.get('column', '?')} "
                  f"[{err.get('code', '')}] {err.get('error', '')}")
        sys.exit(1)

    result_path = result
    if result_path and os.path.exists(result_path):
        with open(result_path, "r") as f:
            results = json.loads(f.read())

        print(f"\n{'='*60}")
        print(f"RESULT: {result_path}")
        print(f"{'='*60}")

        if "Performance" in results:
            perf = results["Performance"]
            print(f"  Net Profit:    ${perf.get('NetProfit', 0):,.2f}")
            print(f"  Total Trades:  {perf.get('TotalTrades', 0)}")
            print(f"  Win Rate:      {perf.get('WinRate', 0):.1f}%")
            print(f"  Profit Factor: {perf.get('ProfitFactor', 0):.2f}")
            print(f"  Sharpe Ratio:  {perf.get('SharpeRatio', 0):.2f}")
            print(f"  Max Drawdown:  ${perf.get('MaxDrawdown', 0):,.2f}")
            print(f"  Avg Trade:     ${perf.get('AvgTrade', 0):,.2f}")

        if results.get("Status") != "Completed":
            print(f"\n  Status: {results.get('Status', 'Unknown')}")

        print(f"\nFull JSON: {result_path}")
        sys.exit(0)
    else:
        print(f"FAILED: No results. Check {os.path.dirname(os.path.abspath(__file__))}\\Logs\\")
        sys.exit(1)


if __name__ == "__main__":
    main()
