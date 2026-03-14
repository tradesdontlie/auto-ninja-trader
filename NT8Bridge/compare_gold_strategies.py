#!/usr/bin/env python3
"""
Compare Gold strategy results side-by-side
Useful for evaluating different strategy versions and parameter sets
"""

import json
from pathlib import Path
from datetime import datetime

def load_result(filepath):
    """Load a JSON result file"""
    with open(filepath, 'r') as f:
        return json.load(f)

def format_currency(value):
    """Format currency with commas and sign"""
    if value >= 0:
        return f"${value:,.0f}"
    else:
        return f"-${abs(value):,.0f}"

def print_comparison(results):
    """Print side-by-side comparison"""

    print("\n" + "=" * 120)
    print("GOLD STRATEGY COMPARISON")
    print("=" * 120)

    # Headers
    headers = ["Metric"] + [r['name'] for r in results]
    col_width = 30

    print(f"{'Metric':<{col_width}}", end="")
    for r in results:
        print(f"{r['name'][:25]:<28}", end="")
    print()
    print("-" * 120)

    # Performance metrics
    metrics = [
        ("Net Profit", "NetProfit", format_currency),
        ("Gross Profit", "GrossProfit", format_currency),
        ("Gross Loss", "GrossLoss", format_currency),
        ("Profit Factor", "ProfitFactor", lambda x: f"{x:.3f}"),
        ("Total Trades", "TotalTrades", lambda x: f"{x:,}"),
        ("Winning Trades", "WinningTrades", lambda x: f"{x:,}"),
        ("Losing Trades", "LosingTrades", lambda x: f"{x:,}"),
        ("Win Rate %", "WinRate", lambda x: f"{x:.1f}%"),
        ("Avg Trade", "AvgTrade", lambda x: f"${x:.2f}"),
        ("Avg Winner", "AvgWinningTrade", lambda x: f"${x:.2f}"),
        ("Avg Loser", "AvgLosingTrade", lambda x: f"${x:.2f}"),
        ("Max Drawdown", "MaxDrawdown", format_currency),
        ("Max DD %", "MaxDrawdownPercent", lambda x: f"{x*100:.2f}%"),
        ("Commission", "Commission", format_currency),
        ("Slippage", "Slippage", format_currency),
        ("Sharpe Ratio", "SharpeRatio", lambda x: f"{x:.2f}"),
    ]

    for label, key, formatter in metrics:
        print(f"{label:<{col_width}}", end="")
        for r in results:
            value = r['data']['Performance'].get(key, 0)
            print(f"{formatter(value):<28}", end="")
        print()

    print("-" * 120)

    # Target check
    print("\nTARGET CHECK (PF >= 1.2, Trades >= 500, Net Profit > 0):")
    print("-" * 120)

    for r in results:
        perf = r['data']['Performance']
        pf = perf.get('ProfitFactor', 0)
        trades = perf.get('TotalTrades', 0)
        net = perf.get('NetProfit', 0)

        pf_pass = "✓" if pf >= 1.2 else "✗"
        trades_pass = "✓" if trades >= 500 else "✗"
        net_pass = "✓" if net > 0 else "✗"

        all_pass = pf >= 1.2 and trades >= 500 and net > 0
        status = "PASS ALL" if all_pass else "FAIL"

        print(f"\n{r['name']}:")
        print(f"  PF >= 1.2: {pf_pass} ({pf:.3f})")
        print(f"  Trades >= 500: {trades_pass} ({trades})")
        print(f"  Net > 0: {net_pass} ({format_currency(net)})")
        print(f"  Overall: {'✓✓✓ ' + status if all_pass else '✗✗✗ ' + status}")

    print("=" * 120)

    # Cost analysis
    print("\nCOST ANALYSIS:")
    print("-" * 120)

    for r in results:
        perf = r['data']['Performance']
        commission = perf.get('Commission', 0)
        slippage = perf.get('Slippage', 0)
        trades = perf.get('TotalTrades', 0)
        gross_profit = perf.get('GrossProfit', 0)
        net_profit = perf.get('NetProfit', 0)

        total_costs = abs(commission) + abs(slippage)
        cost_per_trade = total_costs / trades if trades > 0 else 0
        cost_pct = (total_costs / gross_profit * 100) if gross_profit > 0 else 0

        print(f"\n{r['name']}:")
        print(f"  Total Costs: {format_currency(total_costs)} ({cost_pct:.1f}% of gross profit)")
        print(f"  Cost/Trade: ${cost_per_trade:.2f}")
        print(f"  Commission: {format_currency(commission)}")
        print(f"  Slippage: {format_currency(slippage)}")

    print("=" * 120)

def main():
    results_dir = Path(__file__).parent / "Results"

    print("\nAvailable result files:")
    print("=" * 80)

    # Get all JSON files
    json_files = sorted(results_dir.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)

    # Group by strategy
    strategies = {}
    for f in json_files:
        strategy_name = f.stem.rsplit('_', 2)[0]
        if strategy_name not in strategies:
            strategies[strategy_name] = []
        strategies[strategy_name].append(f)

    print(f"\nStrategies found: {len(strategies)}")
    for strategy, files in strategies.items():
        print(f"  {strategy}: {len(files)} results")

    # Get latest result for each Gold strategy
    gold_strategies = ['ReneBalkeGoldRangeBreakout', 'GCIntradayBreakout', 'GoldHybridOptimized']

    results = []
    for strategy in gold_strategies:
        if strategy in strategies and strategies[strategy]:
            latest = strategies[strategy][0]
            try:
                data = load_result(latest)
                results.append({
                    'name': strategy,
                    'file': latest,
                    'data': data
                })
                print(f"\nLoaded: {strategy}")
                print(f"  File: {latest.name}")
                print(f"  Date: {datetime.fromtimestamp(latest.stat().st_mtime).strftime('%Y-%m-%d %H:%M:%S')}")
            except Exception as e:
                print(f"Error loading {latest}: {e}")

    if len(results) >= 2:
        print_comparison(results)
    else:
        print("\nNeed at least 2 result files to compare. Run backtests first.")
        print("\nRun these commands:")
        print("  python run_rene.py")
        print("  python run_gc_intraday.py")
        print("  python run_gold_hybrid.py")

if __name__ == "__main__":
    main()
