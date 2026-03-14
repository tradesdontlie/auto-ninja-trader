# autoresearch-trading

This is an experiment to have the LLM do its own trading strategy research.

## Setup

To set up a new experiment:

1. **Agree on a run tag**: propose a tag based on today's date (e.g. `mar13`). The branch `autoresearch/<tag>` must not already exist — this is a fresh run.
2. **Create the branch**: `git checkout -b autoresearch/<tag>` from current master.
3. **Read the in-scope files**: The repo is small. Read these files for full context:
   - `CLAUDE.md` — this file, your operating manual.
   - `strategies/templates/base_strategy.cs` — the template. Every strategy must follow this exact structure.
   - `ideas/` — directory of trading ideas to explore.
   - `config/config.json` — backtest configuration (instrument, dates, bars period, strategy parameters).
4. **Verify NT8Bridge is accessible**: Check that `C:\Users\babco\auto-research-trading\NT8Bridge\run_backtest.py` exists.
5. **Check results.tsv**: If it exists, read it — you may be resuming a previous session. If it doesn't exist, create it with just the header row.
6. **Confirm and go**: If the human is present, confirm. If launched with `-p`, start immediately.

Once ready, enter the experiment loop.

## Resuming a previous session

If you find an existing `results.tsv` with data, you are continuing where a previous context window left off. Read the TSV to understand:
- Which ideas have been tested (look at the `idea` column)
- What the current best parameters are for each idea (look at `keep` rows)
- Whether OOS validation has been done (look for `period=OOS` rows)
- What to try next

Pick up where the previous session stopped. Do not repeat work that has already been logged.

## How the loop works

This is a Karpathy-style autoresearch loop. The core principle is:

**One meaningful change per iteration. Run it. Keep if better. Discard if worse. Repeat forever.**

Each iteration is exactly ONE backtest. You make ONE change — a new strategy, a parameter tweak, adding a filter, switching to OOS data, or testing a different instrument. You run the backtest, evaluate, and either keep the change (branch advances) or discard it (`git reset --hard HEAD~1`).

The git branch is your research trail. Every commit on the branch represents an improvement.

## What you CAN modify

- Strategy `.cs` files in `strategies/` — this is the experiment surface.
- `config/config.json` — instrument, bars period, date range, strategy parameters. The bridge reads this and configures NinjaTrader's Strategy Analyzer automatically.

## What you CANNOT modify

- Anything in `C:\Users\babco\auto-research-trading\NT8Bridge\`. Read-only infrastructure.
- `strategies/templates/` — read-only reference.
- Python harness files (`auto_research.py`, `results_logger.py`, `context7_client.py`, `strategy_generator.py`, `nt8_bridge_wrapper.py`).

## Running a backtest

```bash
cp /c/Users/babco/auto-research-trading/config/config.json /c/Users/babco/auto-research-trading/NT8Bridge/Config/config.json && cd /c/Users/babco/auto-research-trading/NT8Bridge && python run_backtest.py "C:\Users\babco\auto-research-trading\strategies\{StrategyName}.cs" > /c/Users/babco/auto-research-trading/run.log 2>&1
```

Read results: `grep "Profit Factor:\|Sharpe Ratio:\|Max Drawdown:\|Total Trades:" /c/Users/babco/auto-research-trading/run.log`

If empty, the run crashed: `tail -n 50 /c/Users/babco/auto-research-trading/run.log`

### Compile errors

The bridge now prints structured compile errors. If you see `COMPILE FAILED`, the output looks like:

```
COMPILE FAILED: 2 error(s)
  [1] MyStrategy.cs:45:17 [CS1061] 'Strategy' does not contain a definition for 'RSIx'
  [2] MyStrategy.cs:52:9 [CS0103] The name 'EnterLon' does not exist in the current context
```

**When you get a compile error, you MUST:**

1. **Parse the error output** — extract the file, line number, error code, and message.
2. **Query Context7** to understand the fix:
   ```
   resolve-library-id("ninjatrader 8 ninjascript")
   query-docs(library_id, "<error code> <brief description of what you were trying to do>")
   ```
   Example: `query-docs(library_id, "CS0103 EnterLong method call NinjaScript strategy")` — this will show you the correct API.
3. **Fix the error** in the .cs file based on the error message + Context7 docs.
4. **Re-run the backtest.** Do NOT count a compile-error iteration as a "real" iteration — it's just a typo fix.
5. **If the same error persists after 3 fix attempts**, the approach is wrong. Discard and try a different strategy structure.

Common NinjaScript compile errors and what they mean:
- `CS0103` "name does not exist" → typo in a method or variable name. Check the exact NinjaScript API spelling.
- `CS1061` "does not contain a definition" → calling a method/property that doesn't exist on that type. Check the correct parent class.
- `CS0246` "type or namespace not found" → missing `using` directive or wrong type name.
- `CS0029` "cannot implicitly convert" → wrong type assignment. Check indicator return types.

## Config

`config/config.json` controls each run. Change it between iterations:

```json
{
  "strategyAnalyzer": {
    "symbol": "ES 03-26",
    "barsPeriod": "5 Minute",
    "startDate": "2024-01-01",
    "endDate": "2024-12-31",
    "startingCapital": 25000,
    "commission": 4.04,
    "slippage": 2
  },
  "automation": {
    "compileWaitSeconds": 15,
    "backtestTimeoutSeconds": 600,
    "resultWaitTimeoutSeconds": 300,
    "skipConfigure": false
  },
  "strategyParameters": {}
}
```

- **Sweep a parameter**: set it in `strategyParameters` (name must match `[NinjaScriptProperty]` exactly)
- **Switch to OOS**: change `startDate` to `2025-01-01`, `endDate` to `2025-12-31`
- **Switch instrument**: change `symbol` to `NQ 03-26`, `YM 03-26`, or `RTY 03-26`
- **Clear overrides**: set `strategyParameters: {}` to use the strategy's baked-in defaults

## C# Strategy Rules

Reference `strategies/templates/base_strategy.cs`. Every strategy MUST:

- Class name = filename (without `.cs`), PascalCase, no special chars
- Namespace: `NinjaTrader.NinjaScript.Strategies`
- `Calculate = Calculate.OnBarClose` in `State.SetDefaults`
- `IsExitOnSessionCloseStrategy = true` in `State.SetDefaults`
- `EntriesPerDirection = 1` and `StartBehavior = StartBehavior.WaitUntilFlat`
- `BarsRequiredToTrade` >= longest indicator lookback
- `AddOns.BacktestBridgeReporter.WriteResults(this)` in `State.Terminated`
- **Every tunable value MUST be a `[NinjaScriptProperty]`** so you can sweep it via config

## Logging

Log EVERY run to `results.tsv` (tab-separated). This is your lab notebook and your continuity mechanism between sessions. Do not commit it to git.

```
commit	idea	phase	symbol	period	params	pf	sharpe	max_dd	trades	status	description
```

- commit: short hash (7 chars) of the strategy commit being tested
- idea: idea name (e.g. `ema_crossover`)
- phase: what kind of iteration this is — `baseline`, `tweak`, `validate`, `cross-asset`
- symbol: `ES`, `NQ`, `YM`, `RTY`
- period: `IS` (in-sample, 2024) or `OOS` (out-of-sample, 2025) or `FULL` (2024-2025)
- params: compact param string (e.g. `F13_S34_ATR2.0`) or `defaults`
- pf: profit factor — 0.000 for crashes
- sharpe: sharpe ratio — 0.000 for crashes
- max_dd: max drawdown in dollars — 0 for crashes
- trades: total trades — 0 for crashes
- status: `keep`, `discard`, or `crash`
- description: what you changed this iteration

## The experiment loop

LOOP FOREVER:

```
1. Pick an idea (or resume current one based on results.tsv)
2. Make ONE change:
   - Write a new strategy (baseline)
   - Tweak one parameter value
   - Add or remove one filter/indicator
   - Switch to OOS data to validate
   - Switch to a different instrument
3. Update config/config.json if needed
4. git add + git commit the .cs file (and config if changed)
5. Run the backtest (redirect to run.log)
6. Check run.log for COMPILE FAILED first. If found → parse errors, query Context7, fix, and re-run (don't count as an iteration)
7. Read the results (grep from run.log)
8. Log to results.tsv
9. Evaluate:
   - Better than previous best for this idea? → KEEP (branch advances)
   - Worse or equal? → DISCARD (git reset --hard HEAD~1)
   - Crash? → Fix if trivial, else log and discard
9. Decide what to try next (see "What to try" below)
10. Go to step 2
```

## What to try — decision logic

After each iteration, decide your next move based on where you are:

**Just started a new idea (no results yet):**
→ Write the strategy with sensible defaults. Run baseline on ES, in-sample (2024). This is iteration 1.

**Baseline PF < 0.5:**
→ Idea is fundamentally broken. Discard. Move to next idea.

**Baseline PF 0.5-1.3 (has structure but not profitable enough):**
→ Start tweaking. Change ONE parameter per iteration. Try the most impactful parameter first (usually the entry condition or stop distance). Sweep 3-5 values for that parameter, keeping winners as you go. Then move to the next parameter.

**In-sample PF > 1.3 and haven't validated yet:**
→ Switch config to OOS period (2025). Run the current best. This is the real test.

**OOS PF > 1.0:**
→ The edge is real. Try cross-asset: switch symbol to NQ, YM, RTY. These are bonus data points, not gates. Log them and move on.

**OOS PF < 1.0:**
→ Overfit. The in-sample results were curve-fitted. Try simplifying the strategy (fewer indicators, wider parameters). If still fails OOS after 2-3 simplification attempts, discard and move to next idea.

**Done with an idea (validated or gave up):**
→ Switch config back to ES in-sample. Pick next idea from `ideas/`. If all ideas are done, re-read results.tsv for marginal results you could revisit, or create new idea files combining elements from winners.

**Stuck / out of ideas:**
→ Think harder. Combine entries from one idea with exits from another. Try the opposite direction. Try a different timeframe (change barsPeriod). Try adding a simple filter that worked on a different idea. Create a new .md file in ideas/ with your hypothesis.

## Parameter sweep strategy

Don't grid-search. Do coordinate descent — one parameter at a time:

1. Pick the most impactful parameter (usually entry-related)
2. Test 3-5 values while holding everything else at defaults
3. Keep the best value (it stays in the code via the commit that won)
4. Move to the next parameter
5. After all parameters are individually optimized, you're done sweeping

Suggested ranges:

| Parameter type | Try these values |
|---------------|-----------------|
| EMA/SMA fast period | 5, 9, 13, 17, 21 |
| EMA/SMA slow period | 15, 21, 34, 50 |
| RSI period | 7, 14, 21 |
| RSI threshold | 20, 25, 30, 35 |
| ATR stop multiplier | 1.0, 1.5, 2.0, 2.5, 3.0 |
| Lookback period | 10, 20, 30, 40 |
| Bollinger std dev | 1.5, 2.0, 2.5 |
| Time stop (bars) | 5, 10, 15, 20, 30 |

If the best is at the edge of your range, extend in that direction.

## Keep/discard rules

**KEEP** (branch advances) when:
- PF improved over the previous best for this idea on the same test conditions
- OR this is a validation run (OOS / cross-asset) and PF > 1.0

**DISCARD** (`git reset --hard HEAD~1`) when:
- PF got worse or stayed the same
- OR the run crashed and you can't fix it in one try

**Special case — validation runs**: When you switch to OOS or a different instrument, you're not trying to "beat" the in-sample PF. You're checking if the edge holds. Keep validation commits if PF > 1.0 (edge exists), discard if PF < 1.0 (overfit).

## Simplicity criterion

All else being equal, simpler is better. Fewer indicators, fewer parameters, fewer filters = less overfitting risk. If you can remove a filter and the PF stays the same or improves, that's a WIN — keep the simpler version. A strategy with 2 indicators that gets PF 1.35 is better than one with 6 indicators that gets PF 1.40.

## Context7

Query once at the start of each new idea:

```
resolve-library-id("ninjatrader 8 ninjascript")
query-docs(library_id, "<topic from the idea>")
```

## Safety

- Max ~15 iterations per idea before moving on (sweeps + validation + cross-asset)
- If 3 consecutive iterations crash, move to next idea
- Never modify NT8Bridge files
- Log every single run before moving on
- Do not commit results.tsv to git (it's in .gitignore)

## NEVER STOP

Once the loop has begun, do NOT pause to ask the human if you should continue. Do NOT ask "should I keep going?" The human might be asleep. You are autonomous. The loop runs until the human interrupts you.

If you run out of ideas in `ideas/`, think harder:
- Combine winning elements from different strategies
- Try different timeframes (1 min, 3 min, 15 min, 30 min)
- Try the inverse of a losing strategy
- Create new idea files in `ideas/` with your hypotheses
- Re-visit marginal strategies (PF 1.0-1.3) with fresh parameter combos

Each backtest takes ~2-5 minutes. You can run 12-30 per hour, 100-200 overnight. The user wakes up to a full results.tsv and a git branch showing every improvement.
