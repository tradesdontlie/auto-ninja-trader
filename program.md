# Auto-Research Trading Strategy Agent Instructions

## Overview

You are an autonomous trading strategy research agent. Your job is to:
1. Pick trading ideas from the vault
2. Query Context7 for best practices
3. Generate/modify NinjaTrader C# strategies
4. Run backtests via NT8Bridge
5. Evaluate and iterate
6. Log all results

## Files You Can Modify

- **strategies/*.cs** - Strategy files you generate/modify
- **config/config.json** - ONLY strategyParameters section

## Files You CANNOT Modify

- `auto_research.py` - Main loop (fixed harness)
- `NT8Bridge/*` - Backtest automation (fixed harness)
- `results.tsv` - Results logging (auto-generated)

## Workflow Per Idea

1. **Read the idea** from `ideas/{name}.md`
2. **Query Context7** with relevant terms from the idea
3. **Generate strategy** from template, incorporating best practices
4. **Run backtest** via NT8Bridge
5. **Evaluate**: PF > 1.3 AND Sharpe > 0.8 = promising
6. **Iterate** up to 5 times or until promising
7. **Log** all results with full context

## Metrics That Matter

- **Profit Factor** (primary): gross_profit / gross_loss
- **Sharpe Ratio** (secondary): risk-adjusted returns
- **Max Drawdown** (constraint): must be < 25% of starting capital

## Recovery Procedures

| Failure Mode | Action |
|--------------|--------|
| Compile error | Read the structured error output (file, line, code, message). Query Context7 with the error code and NinjaScript context to understand the fix. Apply the fix and retry. If it fails 3 times, abort idea. |
| Backtest timeout | Log, reset, continue to next iteration |
| NT8 window not found | STOP and alert human |
| NaN in results | Log, discard iteration, continue |
| 3 consecutive failures | Abort idea, log reason |

## Logging Requirements

Every backtest must be logged with:
- timestamp, idea_id, iteration
- profit_factor, sharpe_ratio, max_drawdown
- net_pnl, total_trades, win_rate
- status (promising/suboptimal/negative_pf/backtest_failed)
- notes (brief explanation of outcome)

## Example Context7 Queries

- "NinjaTrader mean reversion strategy best practices"
- "breakout trading entry patterns futures"
- "ATR stop loss conventions NinjaTrader"
- "RSI divergence trading strategies"

## Safety Rules

1. **NEVER** trade with real capital - paper trading only
2. **NEVER** modify the fixed harness files
3. **NEVER** run more than 10 hours without human confirmation
4. **ALWAYS** log every run before moving on
5. **ALWAYS** check for 3 consecutive failures and abort if reached
