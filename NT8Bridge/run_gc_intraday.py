"""Deploy, compile, and backtest GCIntradayBreakout on GC 5-min from 2018."""
import sys
import time
import json
import os

sys.path.insert(0, r"C:\Users\Zeno\AI\NT8Bridge")

from nt8_auto import (
    connect_nt8, compile_scripts, get_or_open_strategy_analyzer,
    focus, select_strategy, set_field_by_auto_id, set_instrument,
    click_run, wait_for_backtest_completion, ensure_addon_deployed,
    deploy_strategy
)
from pywinauto.keyboard import send_keys

STRATEGY_NAME = "GCIntradayBreakout"
STRATEGY_FILE = os.path.join(r"C:\Users\Zeno\AI\NT8Bridge\Strategies", f"{STRATEGY_NAME}.cs")

start_time = time.time()

print("=" * 60)
print(f"BACKTEST: {STRATEGY_NAME} | GC 60-min | 2018-2026")
print("=" * 60)

# Step 1: Deploy files
print("\n[1] Deploying strategy and addon...")
ensure_addon_deployed()
deploy_strategy(STRATEGY_FILE)
time.sleep(1)

# Step 2: Connect and compile
print("\n[2] Connecting to NT8 and compiling...")
app = connect_nt8()
ok, errors = compile_scripts(app)
if not ok:
    print(f"COMPILE FAILED: {len(errors)} error(s)")
    for i, err in enumerate(errors, 1):
        print(f"  [{i}] {err.get('file', '?')}:{err.get('line', '?')}:{err.get('column', '?')} "
              f"[{err.get('code', '')}] {err.get('error', '')}")
    sys.exit(1)

# Step 3: Open Strategy Analyzer and configure
print("\n[3] Configuring Strategy Analyzer...")
sa = get_or_open_strategy_analyzer(app)
focus(sa)
time.sleep(1)

# Select strategy
print("  Selecting strategy...")
select_strategy(sa, STRATEGY_NAME)
time.sleep(1)

# Set instrument
print("  Setting instrument to GC 04-26...")
set_instrument(sa, "GC 04-26")
time.sleep(1)

# Set bars period to 60
print("  Setting bars period to 60...")
set_field_by_auto_id(sa, "BarsPeriodPropertyGridEditorPDEX_PDEX_Value", "60")
time.sleep(0.5)

# Set dates
print("  Setting date range 2018-01-01 to 2026-01-23...")
set_field_by_auto_id(sa, "NinjaScriptBasePropertyGridEditorPDEX_From", "01/01/2018")
time.sleep(0.5)
set_field_by_auto_id(sa, "NinjaScriptBasePropertyGridEditorPDEX_To", "01/23/2026")
time.sleep(0.5)

# Set slippage
print("  Setting slippage to 2...")
set_field_by_auto_id(sa, "StrategyBasePropertyGridEditorPDEX_Slippage", "2")
time.sleep(0.5)

# Step 4: Run backtest
print("\n[4] Running backtest...")
click_run(sa)
time.sleep(1)
# Minimize all NT8 windows to prevent focus stealing
import ctypes
_user32 = ctypes.windll.user32
for w in app.windows():
    try:
        _user32.ShowWindow(w.handle, 6)  # SW_MINIMIZE
    except:
        pass
time.sleep(4)

# Step 5: Wait for results
print("\n[5] Waiting for results (timeout=600s)...")
result_path = wait_for_backtest_completion(STRATEGY_NAME, start_time, timeout=600)

if result_path:
    with open(result_path, "r") as f:
        results = json.loads(f.read())
    print(f"\n{'=' * 60}")
    print(f"RESULT: {result_path}")
    print(f"{'=' * 60}")
    if "Performance" in results:
        perf = results["Performance"]
        print(f"  Net Profit:      ${perf.get('NetProfit', 0):,.2f}")
        print(f"  Gross Profit:    ${perf.get('GrossProfit', 0):,.2f}")
        print(f"  Gross Loss:      ${perf.get('GrossLoss', 0):,.2f}")
        print(f"  Total Trades:    {perf.get('TotalTrades', 0)}")
        print(f"  Win Rate:        {perf.get('WinRate', 0):.1f}%")
        print(f"  Profit Factor:   {perf.get('ProfitFactor', 0):.4f}")
        print(f"  Sharpe Ratio:    {perf.get('SharpeRatio', 0):.2f}")
        print(f"  Sortino Ratio:   {perf.get('SortinoRatio', 0):.2f}")
        print(f"  Max Drawdown:    ${perf.get('MaxDrawdown', 0):,.2f}")
        print(f"  Avg Trade:       ${perf.get('AvgTrade', 0):,.2f}")
        print(f"  Avg Winner:      ${perf.get('AvgWinningTrade', 0):,.2f}")
        print(f"  Avg Loser:       ${perf.get('AvgLosingTrade', 0):,.2f}")
        print(f"  Commission:      ${perf.get('Commission', 0):,.2f}")
        print(f"  Slippage:        {perf.get('Slippage', 0)} ticks")
    print(f"\nCompleted in {time.time()-start_time:.1f}s")
else:
    print("\nFAILED: No results received.")
    print("Check logs in C:\\Users\\Zeno\\AI\\NT8Bridge\\Logs\\")
    sys.exit(1)
