#!/usr/bin/env python3
"""
Run GoldHybridOptimized strategy backtest with realistic costs
Target: PF >= 1.2, 500+ trades, 2018-2026 backtest period
Commission: $4.04 per side, Slippage: 2 ticks
"""

import json
from pathlib import Path
from nt8_auto import compile_and_run

def main():
    config = {
        "Strategy": "GoldHybridOptimized",
        "Instrument": "GC 03-25",
        "BarType": "Minute",
        "BarInterval": 5,
        "FromDate": "2018-01-01",
        "ToDate": "2026-01-24",

        # Commission and Slippage - REALISTIC COSTS
        "Commission": 4.04,      # $4.04 per contract per side
        "Slippage": 2,            # 2 ticks = $20 per trade (Gold tick = $10)

        # Strategy Parameters - Optimized defaults
        "Parameters": {
            # Range Time (ET)
            "StartHour": 20,
            "StartMinute": 0,
            "EndHour": 23,
            "EndMinute": 0,
            "CancelHour": 13,
            "CancelMinute": 0,
            "CloseHour": 16,
            "CloseMinute": 0,

            # Position sizing and risk
            "PositionSize": 1,
            "StopLossAmount": 3000,
            "ProfitTargetAmount": 6000,
            "MaxTradesPerDay": 2,
            "TrailStopAfterProfit": 3000,
            "TrailStopAmount": 2000,

            # Filters
            "AtrPeriod": 14,
            "MinRangeAtr": 0.4,
            "MaxRangeAtr": 1.8,
            "UseTrendFilter": True,
            "EmaFastPeriod": 20,
            "EmaSlowPeriod": 50,
            "UseAdxFilter": True,
            "AdxPeriod": 14,
            "MinAdxValue": 20,

            # Visual
            "DrawRangeBox": False
        }
    }

    print("=" * 80)
    print("GOLD HYBRID OPTIMIZED STRATEGY BACKTEST")
    print("=" * 80)
    print(f"Strategy: {config['Strategy']}")
    print(f"Instrument: {config['Instrument']}")
    print(f"Period: {config['FromDate']} to {config['ToDate']}")
    print(f"Bar Type: {config['BarInterval']} {config['BarType']}")
    print(f"Commission: ${config['Commission']} per side (${config['Commission']*2} round trip)")
    print(f"Slippage: {config['Slippage']} ticks ($20 per trade)")
    print(f"Total cost per trade: ${config['Commission']*2 + 20:.2f}")
    print()
    print("TARGET METRICS:")
    print("  - Profit Factor >= 1.2")
    print("  - Total Trades >= 500")
    print("  - Net Profit > 0 (with full costs)")
    print("=" * 80)
    print()

    result = compile_and_run(config)

    if result and "Performance" in result:
        perf = result["Performance"]
        print("\n" + "=" * 80)
        print("BACKTEST RESULTS")
        print("=" * 80)
        print(f"Net Profit: ${perf.get('NetProfit', 0):,.0f}")
        print(f"Profit Factor: {perf.get('ProfitFactor', 0):.3f}")
        print(f"Total Trades: {perf.get('TotalTrades', 0)}")
        print(f"Win Rate: {perf.get('WinRate', 0):.1f}%")
        print(f"Avg Trade: ${perf.get('AvgTrade', 0):.2f}")
        print(f"Max Drawdown: ${perf.get('MaxDrawdown', 0):,.0f}")
        print(f"Sharpe Ratio: {perf.get('SharpeRatio', 0):.2f}")
        print(f"Commission: ${perf.get('Commission', 0):,.0f}")
        print(f"Slippage: ${perf.get('Slippage', 0):,.0f}")
        print()

        # Check targets
        pf = perf.get('ProfitFactor', 0)
        trades = perf.get('TotalTrades', 0)
        net = perf.get('NetProfit', 0)

        print("TARGET CHECK:")
        print(f"  PF >= 1.2: {'✓ PASS' if pf >= 1.2 else '✗ FAIL'} ({pf:.3f})")
        print(f"  Trades >= 500: {'✓ PASS' if trades >= 500 else '✗ FAIL'} ({trades})")
        print(f"  Net Profit > 0: {'✓ PASS' if net > 0 else '✗ FAIL'} (${net:,.0f})")
        print("=" * 80)

    return result

if __name__ == "__main__":
    main()
