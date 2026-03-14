# NinjaTrader 8 Autonomous Backtesting Bridge

Python-driven pipeline that autonomously deploys, compiles, configures, and backtests NinjaScript strategies in NinjaTrader 8 via GUI automation (pywinauto). Outputs full results as JSON.

## Architecture

```
C:\Users\Zeno\AI\NT8Bridge\
├── nt8_auto.py               # Core automation engine (pywinauto)
├── run_backtest.py            # CLI entry point
├── BacktestBridge.cs          # NT8 AddOn (compile signal + JSON result writer)
├── Config\
│   └── config.json            # SA settings + strategy parameters
├── Strategies\                # Strategy .cs source files
├── Results\                   # JSON results (auto-generated)
├── Logs\                      # Execution logs
└── README.md
```

## How It Works

The pipeline is fully autonomous — no manual interaction with NinjaTrader needed:

1. **Deploy**: Copies the `.cs` strategy file to NT8's custom strategies folder
2. **Compile**: Presses F5 in NT8, polls for a compile signal file written by BacktestBridge addon
3. **Configure**: Opens Strategy Analyzer, selects the strategy, sets bars period, dates, slippage, and strategy-specific parameters directly via the SA property grid
4. **Run**: Clicks the Run button in Strategy Analyzer
5. **Collect**: Polls for the JSON results file written by BacktestBridge's `OnStateChange(State.Terminated)`

Total pipeline time: ~40-70 seconds depending on strategy complexity.

### BacktestBridge AddOn

The `BacktestBridge.cs` addon runs inside NT8 and handles two things:
- **Compile signal**: Writes `compile_status.signal` on `State.Active` so the Python pipeline knows compilation succeeded (replaces fixed sleep)
- **Result writer**: `BacktestBridgeReporter.WriteResults()` is called from each strategy's `State.Terminated` to write full performance JSON (metrics, trades, equity curve, daily PnL)

The FileSystemWatcher auto-deploy is disabled — only `nt8_auto.py` handles deployment and compilation (single compile path, no double-compile issues).

## Setup

### Prerequisites
- NinjaTrader 8 running with historical data loaded
- Python 3.10+ with `pywinauto` installed
- Strategy Analyzer window open in NT8

### Install the AddOn

Copy `BacktestBridge.cs` to NT8's AddOns folder and compile:
```
%USERPROFILE%\Documents\NinjaTrader 8\bin\Custom\AddOns\BacktestBridge.cs
```

### Instrument & Commission

Set these manually in the Strategy Analyzer before running the pipeline:
- **Instrument**: Select your symbol (e.g., GC, NQ, ES)
- **Commission template**: Select the correct template (pipeline skips this to avoid blind keystrokes)

The pipeline handles everything else (bars period, dates, slippage, strategy parameters).

## Usage

### Basic Run

```bash
python run_backtest.py "C:\Users\Zeno\AI\NT8Bridge\Strategies\GoldADXBreakout.cs"
```

### Configuration

Edit `Config\config.json`:

```json
{
  "strategyAnalyzer": {
    "symbol": "",
    "barsPeriod": "30 Minute",
    "startDate": "2008-01-01",
    "endDate": "2025-12-31",
    "startingCapital": 100000,
    "commission": 4.04,
    "slippage": 2
  },
  "automation": {
    "compileWaitSeconds": 15,
    "backtestTimeoutSeconds": 600,
    "resultWaitTimeoutSeconds": 300,
    "skipConfigure": false
  },
  "strategyParameters": {
    "ADXFastPeriod": 37,
    "ADXSlowPeriod": 64,
    "ExitMAPeriod": 6,
    "BreakoutPeriod": 114,
    "StopATRPeriod": 25,
    "StopATRMult": 1.6,
    "MaxTradesPerDay": 1
  }
}
```

#### Config Sections

| Section | Purpose |
|---------|---------|
| `strategyAnalyzer` | SA-level settings: bars period, date range, slippage |
| `automation` | Pipeline timeouts and behavior flags |
| `strategyParameters` | Strategy-specific NinjaScriptProperty values — set directly in the SA property grid, overriding any cached/default values |

#### Key Fields

| Field | Description |
|-------|-------------|
| `barsPeriod` | Format: `"30 Minute"`, `"1 Day"`, `"5 Tick"` etc. |
| `startDate` / `endDate` | Backtest range (YYYY-MM-DD) |
| `slippage` | Slippage in ticks |
| `skipConfigure` | `true` = skip SA configuration, just select strategy and run |
| `strategyParameters` | Key-value pairs matching the strategy's `[NinjaScriptProperty]` names. The pipeline builds the SA automation ID as `{StrategyName}PropertyGridEditorPDEX_{ParameterName}` and writes each value directly into the property grid. This reliably overrides NT8's cached parameter values. |

### Strategy Parameters

NT8's Strategy Analyzer caches parameter values from the last run. Changing defaults in `SetDefaults` does NOT override cached values. The `strategyParameters` config section solves this by writing values directly into the SA property grid fields.

To find automation IDs for a strategy's parameters, run:
```python
python -c "from nt8_auto import *; inspect_strategy_analyzer()"
```

Look for fields matching `{StrategyName}PropertyGridEditorPDEX_{ParamName}`.

## JSON Result Format

Results are written to `Results\{StrategyName}_{timestamp}.json` and include:

- **Performance metrics**: Net profit, gross profit/loss, profit factor, Sharpe/Sortino ratios, max drawdown, win rate, avg trade, largest win/loss, max consecutive wins/losses, commission, slippage
- **Trade list**: Entry/exit time, price, direction, PnL, cumulative PnL, bars in trade, MAE/MFE, entry/exit signal names
- **Equity curve**: Time-stamped equity and drawdown series
- **Daily PnL**: Daily aggregated returns

## Pipeline Details

### Compile Detection
Instead of a fixed sleep after pressing F5, the pipeline polls for `compile_status.signal` — a JSON file written by BacktestBridge when a strategy reaches `State.Active`. This makes compilation detection fast and reliable (~3-5 seconds).

### Strategy Re-selection
When the target strategy is already selected in SA, the pipeline forces a re-selection (switches to a dummy strategy then back) to ensure NT8 reloads the strategy instance. Combined with `strategyParameters` config, this guarantees the correct parameter values.

### Speed Optimizations
- Adaptive polling (0.5s intervals) instead of fixed sleeps
- Compile signal polling instead of fixed 15s wait
- Minimal UI interaction delays (0.1-0.2s)
- Single compile path (no FileSystemWatcher double-compile)

## Troubleshooting

### Strategy won't compile
- Check NinjaScript Output window in NT8 for errors
- Ensure namespace is `NinjaTrader.NinjaScript.Strategies`
- Verify all `using` statements are present

### Parameters not changing between runs
- Add/update values in `config.json` → `strategyParameters`
- The pipeline sets these directly in the SA property grid, overriding cached values
- Verify with `inspect_strategy_analyzer()` after a run

### Wrong bars period
- Set `barsPeriod` in config (e.g., `"30 Minute"`)
- The BarsPeriodType dropdown automation ID is not reliably found — if the type is wrong, set it manually once in SA; the pipeline will correctly set the value

### No results generated
- Check `Logs\` for error messages
- Verify historical data covers the configured date range
- Ensure BacktestBridge addon is compiled and loaded (check NT8 Output window)
- Confirm the strategy calls `BacktestBridgeReporter.WriteResults(this)` in `State.Terminated`

### Commission switching to wrong template
- Commission template automation is disabled to prevent blind keystrokes selecting the wrong item
- Set the commission template manually in SA before running
