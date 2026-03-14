# Gold Hybrid Strategy - Deployment Guide

## Quick Start

### Step 1: Compile the Strategy

1. Open NinjaTrader 8
2. Go to Tools → NinjaScript Editor
3. Open `GoldHybridOptimized.cs` from:
   ```
   C:\Users\Zeno\AI\NT8Bridge\Strategies\GoldHybridOptimized.cs
   ```
4. Click Compile (F5)
5. Verify no errors

### Step 2: Run Initial Backtest

Open terminal/command prompt in `C:\Users\Zeno\AI\NT8Bridge\`:

```bash
python run_gold_hybrid.py
```

This will:
- Compile the strategy
- Run backtest from 2018-01-01 to 2026-01-24
- Apply realistic costs (Commission: $4.04/side, Slippage: 2 ticks)
- Display results and check targets

**Expected Output:**
```
========================================
BACKTEST RESULTS
========================================
Net Profit: $XXX,XXX
Profit Factor: X.XXX
Total Trades: XXX
Win Rate: XX.X%
...

TARGET CHECK:
  PF >= 1.2: ✓ PASS (X.XXX)
  Trades >= 500: ✓ PASS (XXX)
  Net Profit > 0: ✓ PASS ($XXX,XXX)
```

### Step 3: Optimize (If Needed)

If initial results don't meet targets, run optimization:

```bash
python optimize_gold_hybrid.py
```

This tests 15 parameter variations and saves results to:
```
optimization_results_[timestamp].json
```

Review the top performers and update default parameters in the strategy file if needed.

### Step 4: Compare with Baseline

```bash
python compare_gold_strategies.py
```

This compares:
- ReneBalkeGoldRangeBreakout (baseline)
- GCIntradayBreakout (alternative)
- GoldHybridOptimized (new strategy)

Side-by-side metrics help validate improvements.

## Strategy Configuration

### Default Parameters (Optimized for 2018-2026)

```json
{
  "Range Time (ET)": {
    "StartHour": 20,
    "StartMinute": 0,
    "EndHour": 23,
    "EndMinute": 0,
    "CancelHour": 13,
    "CancelMinute": 0,
    "CloseHour": 16,
    "CloseMinute": 0
  },
  "Position": {
    "PositionSize": 1,
    "StopLossAmount": 3000,
    "ProfitTargetAmount": 6000,
    "MaxTradesPerDay": 2,
    "TrailStopAfterProfit": 3000,
    "TrailStopAmount": 2000
  },
  "Filters": {
    "AtrPeriod": 14,
    "MinRangeAtr": 0.4,
    "MaxRangeAtr": 1.8,
    "UseTrendFilter": true,
    "EmaFastPeriod": 20,
    "EmaSlowPeriod": 50,
    "UseAdxFilter": true,
    "AdxPeriod": 14,
    "MinAdxValue": 20
  }
}
```

## Tuning for Different Market Conditions

### If Market is Trending (High ADX)
✅ Keep both filters enabled
✅ Use tighter ATR range (0.5-1.5)
✅ Higher profit targets (7000)

### If Market is Ranging (Low ADX)
⚠️ Disable ADX filter or lower threshold (15)
⚠️ Tighter stops (2500)
⚠️ Consider reducing trades/day to 1

### If Volatility Increases (High ATR)
📈 Widen stops (3500) and targets (7000)
📈 Loosen ATR range filter (0.3-2.0)
📈 May need to adjust slippage assumption

### If Volatility Decreases (Low ATR)
📉 Tighten stops (2500) and targets (5000)
📉 Stricter ATR range filter (0.5-1.3)
📉 Consider earlier range times (19:00-22:00)

## Cost Assumptions

### Current Settings
- **Commission**: $4.04 per side ($8.08 round trip)
- **Slippage**: 2 ticks = $20 per trade
- **Total**: ~$28 per round trip trade

### For 500 Trades
- Total costs: ~$14,000
- This means strategy must generate >$14,000 gross to be profitable

### Broker Comparison
If your broker offers better rates:
- Update `Commission` in run script
- E.g., some brokers: $2.50/side = $5.00 RT
- Lower costs = higher net profit, easier to hit targets

## Walk-Forward Validation

### In-Sample Optimization (2018-2022)
```python
# In run_gold_hybrid.py, modify:
"FromDate": "2018-01-01",
"ToDate": "2022-12-31",
```

Find best parameters for 2018-2022 period.

### Out-of-Sample Testing (2023-2026)
```python
# Test those parameters on unseen data:
"FromDate": "2023-01-01",
"ToDate": "2026-01-24",
```

**Validation Criteria:**
- PF should remain >= 1.15 (allowing some degradation)
- Trade count should be proportional (~200+ trades for 3 years)
- Win rate shouldn't change dramatically (±5%)

If OOS results are acceptable, strategy is robust.

## Live Trading Checklist

Before deploying to live/paper trading:

### ✅ Pre-Deployment
- [ ] Strategy compiles without errors
- [ ] Backtest PF >= 1.2 with full costs
- [ ] Walk-forward validation passed
- [ ] Understand all parameters and their effects
- [ ] Commission/slippage match your broker
- [ ] Position size appropriate for account ($50k+ recommended for 1 contract)

### ✅ Initial Deployment
- [ ] Start with paper trading (simulated)
- [ ] Monitor for 1 month minimum
- [ ] Verify entries match backtest logic
- [ ] Check fill prices match slippage assumptions
- [ ] Track actual commissions vs. assumptions

### ✅ Risk Management
- [ ] Set maximum daily loss limit
- [ ] Set maximum weekly loss limit
- [ ] Have plan for losing streaks (reduce size or pause)
- [ ] Keep detailed trade journal
- [ ] Review performance weekly

### ✅ Ongoing Monitoring
- [ ] Track rolling 30-day metrics
- [ ] Compare live vs. backtest performance
- [ ] Adjust parameters if market regime changes
- [ ] Re-optimize quarterly on recent data
- [ ] Stay within 2x max backtest drawdown

## Troubleshooting

### Issue: PF < 1.2
**Solutions:**
1. Run optimizer to find better parameters
2. Increase selectivity (higher MinAdxValue, tighter ATR range)
3. Widen profit targets to 7000
4. Enable both filters (EMA + ADX)

### Issue: Trades < 500
**Solutions:**
1. Loosen ATR range (0.3-2.0)
2. Disable one filter
3. Increase MaxTradesPerDay to 3
4. Adjust range times (try 19:00-22:00)

### Issue: High Drawdown
**Solutions:**
1. Reduce StopLossAmount
2. Enable TrailingStop
3. Add/strengthen filters
4. Reduce MaxTradesPerDay to 1

### Issue: Low Win Rate (<35%)
**Solutions:**
1. Check if trend filter is working correctly
2. Ensure ADX filter is enabled
3. May need to adjust range times
4. Consider tighter ATR range filter

### Issue: Strategy Not Compiling
**Solutions:**
1. Check all brackets matched
2. Verify NinjaScript namespace correct
3. Ensure all indicators (ATR, EMA, ADX) available
4. Check NinjaTrader version (requires NT8)

## Performance Tracking Template

### Daily Log
| Date | Trades | Win/Loss | Net P/L | Running PF | Notes |
|------|--------|----------|---------|------------|-------|
| 2026-01-24 | 1 | W | +$5,200 | - | Good breakout, ADX 28 |
| 2026-01-25 | 0 | - | $0 | - | No setup, range too small |

### Weekly Summary
- Total Trades: X
- Winners: X (X%)
- Net P/L: $X,XXX
- Largest Win: $X,XXX
- Largest Loss: $X,XXX
- Current PF: X.XX
- Notes: [Market conditions, observations]

### Monthly Review
- Compare to backtest expectations
- Adjust parameters if needed
- Calculate Sharpe ratio
- Review drawdown vs. backtest max
- Decision: Continue / Adjust / Pause

## Files Reference

### Strategy Files
- `GoldHybridOptimized.cs` - Main strategy (deploy this)
- `ReneBalkeGoldRangeBreakout.cs` - Baseline strategy
- `GCIntradayBreakout.cs` - Alternative strategy

### Execution Scripts
- `run_gold_hybrid.py` - Single backtest
- `optimize_gold_hybrid.py` - Parameter optimization
- `compare_gold_strategies.py` - Strategy comparison
- `run_rene.py` - Baseline backtest
- `run_gc_intraday.py` - Alternative backtest

### Documentation
- `GOLD_STRATEGY_README.md` - Complete strategy documentation
- `DEPLOYMENT_GUIDE.md` - This file
- `README.md` - General project info

### Utilities
- `nt8_auto.py` - NinjaTrader automation
- `_analyze_results.py` - Results analysis
- `BacktestBridgeReporter.cs` - Results reporting

## Support & Updates

### Optimization Schedule
- **Monthly**: Quick parameter check on recent data
- **Quarterly**: Full re-optimization (walk-forward)
- **Yearly**: Strategy review and potential redesign

### Market Condition Monitoring
Watch for regime changes:
- Volatility shifts (ATR trending up/down)
- Trend changes (sustained uptrend/downtrend)
- Range expansion/contraction
- Session behavior changes

Adjust parameters or pause trading if:
- 3+ consecutive days of max daily loss
- Weekly PF drops below 1.0
- Drawdown exceeds 2x backtest max
- Market structure fundamentally changes

## Next Steps

1. ✅ Compile strategy in NinjaTrader 8
2. ✅ Run initial backtest: `python run_gold_hybrid.py`
3. ⏳ Review results against targets
4. ⏳ Optimize if needed: `python optimize_gold_hybrid.py`
5. ⏳ Walk-forward validation
6. ⏳ Paper trade for 1 month
7. ⏳ Live trade with small size
8. ⏳ Scale up gradually

---

**Version**: 1.0
**Last Updated**: 2026-01-24
**Target Platform**: NinjaTrader 8
**Instrument**: Gold Futures (GC)
**Timeframe**: 5-Minute Bars
**Session**: 24-Hour Gold Futures Market

**Risk Warning**: All trading involves risk. Past performance is not indicative of future results. Only trade with capital you can afford to lose.
