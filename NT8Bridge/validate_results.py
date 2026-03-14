"""
Validate backtest results against all criteria:
1. ProfitFactor >= 1.2
2. TotalTrades >= 500
3. Date range starts in 2018
4. Commission and Slippage properly applied
"""
import json
import os
import sys
from datetime import datetime

RESULTS_DIR = r"C:\Users\Zeno\AI\NT8Bridge\Results"
STRATEGY_NAME = "ReneBalkeGoldRangeBreakout"

def validate_result(filepath):
    """Validate a single result file against all criteria."""
    with open(filepath, 'r') as f:
        data = json.load(f)

    perf = data.get("Performance", {})
    trades = data.get("Trades", [])

    # Extract key metrics
    profit_factor = perf.get("ProfitFactor", 0)
    total_trades = perf.get("TotalTrades", 0)
    commission = perf.get("Commission", 0)
    slippage = perf.get("Slippage", 0)
    net_profit = perf.get("NetProfit", 0)
    win_rate = perf.get("WinRate", 0)
    sharpe = perf.get("SharpeRatio", 0)
    max_dd = perf.get("MaxDrawdown", 0)

    # Check date range
    start_date = None
    if trades and len(trades) > 0:
        entry_time_str = trades[0].get("EntryTime", "")
        if entry_time_str:
            start_date = datetime.strptime(entry_time_str, "%Y-%m-%d %H:%M:%S")

    # Validation checks
    checks = {
        "ProfitFactor >= 1.2": profit_factor >= 1.2,
        "TotalTrades >= 500": total_trades >= 500,
        "Starts in 2018": start_date and start_date.year == 2018 if start_date else False,
        "Commission Applied": commission != 0,
        "Slippage Applied": slippage != 0
    }

    all_passed = all(checks.values())

    return {
        "file": os.path.basename(filepath),
        "profit_factor": profit_factor,
        "total_trades": total_trades,
        "commission": commission,
        "slippage": slippage,
        "net_profit": net_profit,
        "win_rate": win_rate,
        "sharpe": sharpe,
        "max_dd": max_dd,
        "start_date": start_date.strftime("%Y-%m-%d") if start_date else "Unknown",
        "checks": checks,
        "all_passed": all_passed
    }

def main():
    # Find all ReneBalkeGoldRangeBreakout results
    results = []
    for filename in os.listdir(RESULTS_DIR):
        if filename.startswith(STRATEGY_NAME) and filename.endswith(".json"):
            filepath = os.path.join(RESULTS_DIR, filename)
            try:
                result = validate_result(filepath)
                results.append(result)
            except Exception as e:
                print(f"Error processing {filename}: {e}")

    # Sort by profit factor
    results.sort(key=lambda x: x["profit_factor"], reverse=True)

    print("=" * 100)
    print(f"VALIDATION REPORT - {STRATEGY_NAME}")
    print("=" * 100)
    print()

    # Summary
    total_files = len(results)
    passed_all = sum(1 for r in results if r["all_passed"])

    print(f"Total Results Found: {total_files}")
    print(f"Passed All Criteria: {passed_all}")
    print()

    # Detailed results
    for i, result in enumerate(results[:10], 1):
        print(f"\n{'='*100}")
        print(f"#{i} - {result['file']}")
        print(f"{'='*100}")
        print(f"  Profit Factor:    {result['profit_factor']:.3f}  {'PASS' if result['checks']['ProfitFactor >= 1.2'] else 'FAIL'}")
        print(f"  Total Trades:     {result['total_trades']:,}      {'PASS' if result['checks']['TotalTrades >= 500'] else 'FAIL'}")
        print(f"  Start Date:       {result['start_date']}  {'PASS' if result['checks']['Starts in 2018'] else 'FAIL'}")
        print(f"  Commission:       ${result['commission']:,.2f}   {'PASS' if result['checks']['Commission Applied'] else 'FAIL - NOT APPLIED'}")
        print(f"  Slippage:         {result['slippage']} ticks   {'PASS' if result['checks']['Slippage Applied'] else 'FAIL - NOT APPLIED'}")
        print(f"  Net Profit:       ${result['net_profit']:,.2f}")
        print(f"  Win Rate:         {result['win_rate']:.1f}%")
        print(f"  Sharpe Ratio:     {result['sharpe']:.2f}")
        print(f"  Max Drawdown:     ${result['max_dd']:,.2f}")
        print()
        if result['all_passed']:
            print("  STATUS: PASSED ALL CRITERIA")
        else:
            print("  STATUS: FAILED - Missing requirements:")
            for check, passed in result['checks'].items():
                if not passed:
                    print(f"    - {check}")

    print("\n" + "=" * 100)
    if passed_all > 0:
        print(f"SUCCESS: {passed_all} result(s) meet all criteria!")
        return 0
    else:
        print("FAILED: No results meet all criteria. Commission/Slippage need to be configured in NT8.")
        return 1

if __name__ == "__main__":
    sys.exit(main())
