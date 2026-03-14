"""Quick script to backtest ReneBalkeGoldRangeBreakout from 2015."""
import sys
import time
import json

sys.path.insert(0, r"C:\Users\Zeno\AI\NT8Bridge")

from nt8_auto import (
    connect_nt8, compile_scripts, get_or_open_strategy_analyzer,
    focus, select_strategy, set_field_by_auto_id, click_run,
    wait_for_backtest_completion, ensure_addon_deployed, load_config
)

strategy_name = "ReneBalkeGoldRangeBreakout"
start_time = time.time()

print("=" * 60)
print(f"BACKTEST: {strategy_name} from 2015")
print("=" * 60)

# Ensure addon is deployed
ensure_addon_deployed()

# Connect
app = connect_nt8()

# Compile (picks up the reporter addition)
ok = compile_scripts(app)
if not ok:
    print("FAILED: Compilation error")
    sys.exit(1)

# Open/focus SA
sa = get_or_open_strategy_analyzer(app)
focus(sa)
time.sleep(0.5)

# Strategy is already loaded - just verify
select_strategy(sa, strategy_name)
time.sleep(1)

# Set dates to start from 2015
print("Setting dates...")
set_field_by_auto_id(sa, "NinjaScriptBasePropertyGridEditorPDEX_From", "01/01/2015")
time.sleep(0.5)
set_field_by_auto_id(sa, "NinjaScriptBasePropertyGridEditorPDEX_To", "12/31/2025")
time.sleep(0.5)

# Run
click_run(sa)
time.sleep(3)

# Wait for results
result_path = wait_for_backtest_completion(strategy_name, start_time, timeout=300)

if result_path:
    with open(result_path, "r") as f:
        results = json.loads(f.read())
    print(f"\n{'=' * 60}")
    print(f"RESULT: {result_path}")
    print(f"{'=' * 60}")
    if "Performance" in results:
        perf = results["Performance"]
        print(f"  Net Profit:    ${perf.get('NetProfit', 0):,.2f}")
        print(f"  Total Trades:  {perf.get('TotalTrades', 0)}")
        print(f"  Win Rate:      {perf.get('WinRate', 0):.1f}%")
        print(f"  Profit Factor: {perf.get('ProfitFactor', 0):.2f}")
        print(f"  Max Drawdown:  ${perf.get('MaxDrawdown', 0):,.2f}")
    print(f"\nCompleted in {time.time()-start_time:.1f}s")
else:
    print("FAILED: No results received")
    sys.exit(1)
