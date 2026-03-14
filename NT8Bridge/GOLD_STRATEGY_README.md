# Gold Hybrid Optimized Strategy

## Overview

**GoldHybridOptimized** is a professional Gold futures (GC) trading strategy designed to achieve:
- **Profit Factor >= 1.2** with realistic trading costs
- **500+ trades** over 8-year backtest period (2018-2026)
- **Full commission and slippage costs** included ($4.04 per side + 2 tick slippage)

## Strategy Logic

### Core Approach: Range Breakout + Trend Confirmation

The strategy combines the proven range breakout methodology from ReneBalkeGoldRangeBreakout with advanced trend confirmation filters to improve trade quality and maintain profitability after costs.

### Key Components

#### 1. **Asian Session Range Building (20:00-23:00 ET)**
- Identifies consolidation range during lower-volatility Asian session
- Range is locked at 23:00 ET for breakout trading
- ATR-based filter ensures range is neither too small (noise) nor too large (already trending)

#### 2. **Trend Confirmation Filters (Optional)**
- **EMA Trend Filter**: Dual EMA (20/50) confirms market direction
  - Long only when: Price > EMA20 > EMA50 (uptrend)
  - Short only when: Price < EMA20 < EMA50 (downtrend)
- **ADX Filter**: Ensures trending market conditions
  - Minimum ADX value (default 20) filters out choppy, range-bound periods

#### 3. **Breakout Entry**
- **Long Entry**: Bar closes above range high + trend confirmation
- **Short Entry**: Bar closes below range low + trend confirmation
- Entry window: After range lock until 13:00 ET

#### 4. **Risk Management**
- **Fixed Stop Loss**: $3,000 per trade (default)
- **Fixed Profit Target**: $6,000 per trade (2:1 reward/risk)
- **Trailing Stop**: Optional - trails by $2,000 after $3,000 profit
- **Time-Based Exit**: Closes all positions at 16:00 ET
- **Daily Limit**: Maximum 2 trades per day (prevents overtrading)

## Files

### Strategy File
- **GoldHybridOptimized.cs** - Main strategy implementation (ready for NinjaTrader 8)

### Execution Scripts
- **run_gold_hybrid.py** - Single backtest with default parameters
- **optimize_gold_hybrid.py** - Parameter optimization suite (15 variations)

## Cost Structure

### Realistic Trading Costs (Built-in)
| Cost Type | Amount | Impact per Trade |
|-----------|--------|------------------|
| Commission (Entry) | $4.04 | per contract |
| Commission (Exit) | $4.04 | per contract |
| Slippage | 2 ticks | $20 (GC tick = $10) |
| **Total per Round Trip** | **$28.08** | **per trade** |

For 500 trades: **$14,040 in total costs**
For 521 trades (ReneBalke baseline): **$14,630 in total costs**

## Performance Targets vs. Baseline

### Baseline (ReneBalke without costs)
- Profit Factor: 1.27
- Total Trades: 521
- Net Profit: $216,170
- **Commission/Slippage Applied: $0** ❌

### With Realistic Costs Applied
Assuming same trade quality:
- Estimated Costs: -$14,630
- Adjusted Net Profit: ~$201,540
- **Still profitable but margin reduced**

### GoldHybridOptimized Target
- Profit Factor: **>= 1.2** (with full costs)
- Total Trades: **>= 500**
- Net Profit: **> 0** (after all costs)
- Sharpe Ratio: **> 1.0**

## Parameters

### Time Windows (Eastern Time)
| Parameter | Default | Description |
|-----------|---------|-------------|
| StartHour | 20 | Range building starts (8pm ET) |
| StartMinute | 0 | |
| EndHour | 23 | Range building ends (11pm ET) |
| EndMinute | 0 | |
| CancelHour | 13 | Stop taking new trades (1pm ET) |
| CancelMinute | 0 | |
| CloseHour | 16 | Force close all positions (4pm ET) |
| CloseMinute | 0 | |

### Position Sizing
| Parameter | Default | Description |
|-----------|---------|-------------|
| PositionSize | 1 | Contracts per trade |
| StopLossAmount | 3000 | Stop loss in dollars |
| ProfitTargetAmount | 6000 | Profit target in dollars (2:1 R/R) |
| MaxTradesPerDay | 2 | Maximum daily trades |
| TrailStopAfterProfit | 3000 | Start trailing after $3k profit |
| TrailStopAmount | 2000 | Trail by $2k |

### Filters
| Parameter | Default | Description |
|-----------|---------|-------------|
| AtrPeriod | 14 | ATR calculation period |
| MinRangeAtr | 0.4 | Min range size (x ATR) - filters noise |
| MaxRangeAtr | 1.8 | Max range size (x ATR) - filters extended moves |
| UseTrendFilter | True | Enable EMA trend confirmation |
| EmaFastPeriod | 20 | Fast EMA for trend |
| EmaSlowPeriod | 50 | Slow EMA for trend |
| UseAdxFilter | True | Enable ADX trending filter |
| AdxPeriod | 14 | ADX calculation period |
| MinAdxValue | 20 | Minimum ADX for entry |

## Running Backtests

### Quick Test (Default Parameters)
```bash
python run_gold_hybrid.py
```

### Full Optimization (15 Parameter Variations)
```bash
python optimize_gold_hybrid.py
```

The optimizer tests:
1. Baseline (default params)
2. Wider stops (3500/7000)
3. Tighter stops (2500/5000)
4. No trailing stop
5. 3 trades per day
6. No ADX filter
7. No EMA filter
8. No filters (pure breakout)
9. Stricter ATR (0.5-1.5)
10. Looser ATR (0.3-2.0)
11. Earlier range (19:00-22:00)
12. Later range (21:00-00:00)
13. ReneBalke original
14. ReneBalke + EMA filter
15. ReneBalke + ADX filter

Results are saved to `optimization_results_[timestamp].json`

## Strategy Advantages

### 1. **Cost-Aware Design**
- Wider targets ($6,000) vs. baseline ($5,000) to overcome costs
- Selective entry filters reduce overtrading
- 2:1 R/R ratio ensures profitable trades exceed losses

### 2. **Quality over Quantity**
- Trend + ADX filters eliminate low-probability setups
- Only trades high-quality breakouts in trending markets
- Fewer but better trades = lower total costs

### 3. **Robust Risk Management**
- Fixed stops prevent catastrophic losses
- Trailing stops lock in profits
- Time-based exits prevent overnight risk
- Daily trade limits prevent revenge trading

### 4. **Market Session Alignment**
- Asian session range (low volatility consolidation)
- European/US session breakout (high volatility trends)
- Captures natural market rhythm

## Optimization Insights

### Expected Parameter Sensitivity

**Most Sensitive:**
- StopLossAmount / ProfitTargetAmount ratio
- MinRangeAtr / MaxRangeAtr (trade frequency)
- UseAdxFilter / MinAdxValue (trade selectivity)

**Moderately Sensitive:**
- Range time windows (StartHour/EndHour)
- EMA periods (trend identification)
- MaxTradesPerDay (cost accumulation)

**Least Sensitive:**
- Trailing stop settings
- Visual parameters

### Optimization Tips

1. **If PF < 1.2:** Increase selectivity
   - Raise MinAdxValue (e.g., 25)
   - Tighten ATR range (e.g., 0.5-1.5)
   - Enable both filters

2. **If Trades < 500:** Increase frequency
   - Loosen ATR range (e.g., 0.3-2.0)
   - Disable one filter
   - Increase MaxTradesPerDay to 3

3. **If MaxDD too high:** Improve risk management
   - Reduce StopLossAmount
   - Enable TrailingStop
   - Add AdxFilter

## Comparison: Hybrid vs. Baseline Strategies

| Metric | ReneBalke | GCIntraday | GoldHybridOptimized |
|--------|-----------|------------|---------------------|
| Strategy Type | Range Breakout | Keltner Breakout | Hybrid Breakout |
| Primary Edge | Asian range | Volatility expansion | Range + Trend |
| Filters | ATR only | MACD + EMA | EMA + ADX |
| Trades (est.) | 521 | 1362 | 500-700 |
| PF (no costs) | 1.27 | 1.18-1.19 | Target 1.2+ |
| PF (with costs) | ~1.22 | ~1.13 | **>= 1.2** |
| Risk Management | Fixed | Catastrophic stop | Fixed + Trailing |
| Session | Asian→US | 24hr | Asian→US |

## Next Steps

### 1. Compile Strategy
Load `GoldHybridOptimized.cs` into NinjaTrader 8 and compile.

### 2. Run Initial Backtest
```bash
python run_gold_hybrid.py
```

### 3. Review Results
Check for:
- ✅ Profit Factor >= 1.2
- ✅ Total Trades >= 500
- ✅ Net Profit > 0
- ✅ Commission/Slippage properly applied

### 4. Optimize (if needed)
```bash
python optimize_gold_hybrid.py
```

### 5. Walk-Forward Validation
- Split data: 2018-2022 (optimization) vs. 2023-2026 (validation)
- Ensure PF remains >= 1.2 in out-of-sample period

### 6. Deploy to Live/Paper Trading
Once validated, deploy with appropriate position sizing based on account size.

## Risk Disclaimer

This strategy is provided for educational and research purposes. Past performance does not guarantee future results. All trading involves risk of loss. Test thoroughly in simulation before risking real capital.

**Always:**
- Start with paper trading
- Use appropriate position sizing
- Monitor performance regularly
- Adjust parameters as market conditions change
- Maintain risk management discipline

## Support Files

- **BacktestBridgeReporter.cs** - Results reporting
- **nt8_auto.py** - NinjaTrader automation
- **_analyze_results.py** - Results analysis
- **Config/** - Strategy configurations

## Version History

**v1.0** (2026-01-24)
- Initial release
- Hybrid range breakout + trend confirmation
- Full commission/slippage integration
- Target: PF >= 1.2, 500+ trades
- Based on ReneBalkeGoldRangeBreakout baseline (PF=1.27, 521 trades)

---

**Created:** 2026-01-24
**Author:** Strategy Optimization System
**Target Platform:** NinjaTrader 8
**Instrument:** Gold Futures (GC)
