#!/usr/bin/env python3
"""
Optimize GoldHybridOptimized strategy parameters
Tests multiple combinations to find best PF with realistic costs
"""

import json
import time
from pathlib import Path
from nt8_auto import compile_and_run
from datetime import datetime

def run_variation(base_config, params, label):
    """Run a single parameter variation"""
    config = base_config.copy()
    config["Parameters"].update(params)

    print(f"\nTesting: {label}")
    print(f"  Params: {params}")

    result = compile_and_run(config)

    if result and "Performance" in result:
        perf = result["Performance"]
        pf = perf.get('ProfitFactor', 0)
        trades = perf.get('TotalTrades', 0)
        net = perf.get('NetProfit', 0)
        wr = perf.get('WinRate', 0)

        print(f"  Result: PF={pf:.3f}, Trades={trades}, Net=${net:,.0f}, WR={wr:.1f}%")

        return {
            "label": label,
            "params": params,
            "pf": pf,
            "trades": trades,
            "net": net,
            "wr": wr,
            "result": result
        }

    return None

def main():
    base_config = {
        "Strategy": "GoldHybridOptimized",
        "Instrument": "GC 03-25",
        "BarType": "Minute",
        "BarInterval": 5,
        "FromDate": "2018-01-01",
        "ToDate": "2026-01-24",
        "Commission": 4.04,
        "Slippage": 2,
        "Parameters": {
            "StartHour": 20,
            "StartMinute": 0,
            "EndHour": 23,
            "EndMinute": 0,
            "CancelHour": 13,
            "CancelMinute": 0,
            "CloseHour": 16,
            "CloseMinute": 0,
            "PositionSize": 1,
            "StopLossAmount": 3000,
            "ProfitTargetAmount": 6000,
            "MaxTradesPerDay": 2,
            "TrailStopAfterProfit": 3000,
            "TrailStopAmount": 2000,
            "AtrPeriod": 14,
            "MinRangeAtr": 0.4,
            "MaxRangeAtr": 1.8,
            "UseTrendFilter": True,
            "EmaFastPeriod": 20,
            "EmaSlowPeriod": 50,
            "UseAdxFilter": True,
            "AdxPeriod": 14,
            "MinAdxValue": 20,
            "DrawRangeBox": False
        }
    }

    print("=" * 80)
    print("GOLD HYBRID OPTIMIZATION")
    print("=" * 80)
    print(f"Testing multiple parameter combinations...")
    print(f"Commission: $4.04/side, Slippage: 2 ticks")
    print(f"Period: 2018-01-01 to 2026-01-24")
    print("=" * 80)

    results = []

    # Test 1: Baseline (default params)
    results.append(run_variation(
        base_config,
        {},
        "Baseline - Default params"
    ))

    # Test 2: Wider stops and targets
    results.append(run_variation(
        base_config,
        {"StopLossAmount": 3500, "ProfitTargetAmount": 7000},
        "Wider stops (3500/7000)"
    ))

    # Test 3: Tighter stops and targets
    results.append(run_variation(
        base_config,
        {"StopLossAmount": 2500, "ProfitTargetAmount": 5000},
        "Tighter stops (2500/5000)"
    ))

    # Test 4: No trailing stop
    results.append(run_variation(
        base_config,
        {"TrailStopAfterProfit": 0},
        "No trailing stop"
    ))

    # Test 5: More trades per day
    results.append(run_variation(
        base_config,
        {"MaxTradesPerDay": 3},
        "Max 3 trades/day"
    ))

    # Test 6: No ADX filter
    results.append(run_variation(
        base_config,
        {"UseAdxFilter": False},
        "No ADX filter"
    ))

    # Test 7: No trend filter
    results.append(run_variation(
        base_config,
        {"UseTrendFilter": False},
        "No EMA trend filter"
    ))

    # Test 8: No filters at all
    results.append(run_variation(
        base_config,
        {"UseTrendFilter": False, "UseAdxFilter": False},
        "No filters (pure breakout)"
    ))

    # Test 9: Stricter ATR range
    results.append(run_variation(
        base_config,
        {"MinRangeAtr": 0.5, "MaxRangeAtr": 1.5},
        "Stricter ATR range (0.5-1.5)"
    ))

    # Test 10: Looser ATR range
    results.append(run_variation(
        base_config,
        {"MinRangeAtr": 0.3, "MaxRangeAtr": 2.0},
        "Looser ATR range (0.3-2.0)"
    ))

    # Test 11: Earlier range (Asian session)
    results.append(run_variation(
        base_config,
        {"StartHour": 19, "EndHour": 22},
        "Earlier range (19:00-22:00)"
    ))

    # Test 12: Later range
    results.append(run_variation(
        base_config,
        {"StartHour": 21, "EndHour": 0},
        "Later range (21:00-00:00)"
    ))

    # Test 13: ReneBalke original settings (best known)
    results.append(run_variation(
        base_config,
        {
            "StartHour": 20,
            "StartMinute": 5,
            "EndHour": 23,
            "EndMinute": 5,
            "CancelHour": 12,
            "CancelMinute": 55,
            "CloseHour": 15,
            "CloseMinute": 55,
            "StopLossAmount": 2500,
            "ProfitTargetAmount": 5000,
            "MinRangeAtr": 0.3,
            "MaxRangeAtr": 2.0,
            "UseTrendFilter": False,
            "UseAdxFilter": False
        },
        "ReneBalke original settings"
    ))

    # Test 14: ReneBalke + trend filter only
    results.append(run_variation(
        base_config,
        {
            "StartHour": 20,
            "StartMinute": 5,
            "EndHour": 23,
            "EndMinute": 5,
            "StopLossAmount": 2500,
            "ProfitTargetAmount": 5000,
            "MinRangeAtr": 0.3,
            "MaxRangeAtr": 2.0,
            "UseTrendFilter": True,
            "UseAdxFilter": False
        },
        "ReneBalke + EMA trend filter"
    ))

    # Test 15: ReneBalke + ADX filter only
    results.append(run_variation(
        base_config,
        {
            "StartHour": 20,
            "StartMinute": 5,
            "EndHour": 23,
            "EndMinute": 5,
            "StopLossAmount": 2500,
            "ProfitTargetAmount": 5000,
            "MinRangeAtr": 0.3,
            "MaxRangeAtr": 2.0,
            "UseTrendFilter": False,
            "UseAdxFilter": True
        },
        "ReneBalke + ADX filter"
    ))

    # Sort results
    valid_results = [r for r in results if r is not None]
    valid_results.sort(key=lambda x: x['pf'], reverse=True)

    # Print summary
    print("\n\n" + "=" * 100)
    print("OPTIMIZATION RESULTS (sorted by Profit Factor)")
    print("=" * 100)
    print(f"{'Rank':<5} {'Label':<40} {'PF':<8} {'Trades':<8} {'Net $':<15} {'WR%':<8}")
    print("-" * 100)

    for i, r in enumerate(valid_results, 1):
        print(f"{i:<5} {r['label']:<40} {r['pf']:<8.3f} {r['trades']:<8} ${r['net']:<14,.0f} {r['wr']:<8.1f}")

    print("=" * 100)

    # Find best that meets criteria
    print("\nBEST RESULTS MEETING CRITERIA (PF >= 1.2, Trades >= 500):")
    print("-" * 100)

    meeting_criteria = [r for r in valid_results if r['pf'] >= 1.2 and r['trades'] >= 500]

    if meeting_criteria:
        for i, r in enumerate(meeting_criteria[:3], 1):
            print(f"\n#{i}: {r['label']}")
            print(f"   PF={r['pf']:.3f}, Trades={r['trades']}, Net=${r['net']:,.0f}, WR={r['wr']:.1f}%")
            print(f"   Parameters: {r['params']}")
    else:
        print("No configurations met both criteria. Best by PF:")
        if valid_results:
            r = valid_results[0]
            print(f"\n{r['label']}")
            print(f"   PF={r['pf']:.3f}, Trades={r['trades']}, Net=${r['net']:,.0f}, WR={r['wr']:.1f}%")

    # Save detailed results
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = Path(__file__).parent / f"optimization_results_{timestamp}.json"

    with open(output_file, 'w') as f:
        json.dump(valid_results, f, indent=2, default=str)

    print(f"\nDetailed results saved to: {output_file}")
    print("=" * 100)

if __name__ == "__main__":
    main()
