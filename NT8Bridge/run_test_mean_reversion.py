"""
Backtest TestMeanReversion on NQ 60-min from 2015.
Deploys, compiles, inspects strategy picker, selects strategy, configures, runs.
"""
import sys
import time
import json

sys.path.insert(0, r"C:\Users\Zeno\AI\NT8Bridge")

from nt8_auto import (
    connect_nt8, compile_scripts, get_or_open_strategy_analyzer,
    focus, find_ctrl, set_field_by_auto_id, set_instrument, click_run,
    wait_for_backtest_completion, ensure_addon_deployed, deploy_strategy,
    load_config, format_date
)
from pywinauto import Desktop
from pywinauto.keyboard import send_keys
import os

STRATEGY_PATH = r"C:\Users\Zeno\AI\NT8Bridge\Strategies\TestMeanReversion.cs"
strategy_name = "TestMeanReversion"
start_time = time.time()

print("=" * 60)
print(f"BACKTEST: {strategy_name} | NQ 60-min | 2015-2025")
print("=" * 60)

# Step 1: Deploy
print("\n[1/6] Deploying files...")
ensure_addon_deployed()
deploy_strategy(STRATEGY_PATH)

# Step 2: Connect
print("\n[2/6] Connecting to NT8...")
app = connect_nt8()

# Step 3: Compile
print("\n[3/6] Compiling NinjaScript (F5)...")
ok = compile_scripts(app)
if not ok:
    print("FAILED: Compilation error")
    sys.exit(1)
print("Compilation OK.")

# Step 4: Open Strategy Analyzer
print("\n[4/6] Opening Strategy Analyzer...")
sa = get_or_open_strategy_analyzer(app)
focus(sa)
time.sleep(1)

# Step 5: Inspect and select strategy
print("\n[5/6] Inspecting strategy picker...")

# Find the NinjaScriptSelector
ns_ctrl = find_ctrl(sa, auto_id="NinjaScriptSelector", control_type="Custom")
if not ns_ctrl:
    print("ERROR: NinjaScriptSelector not found")
    sys.exit(1)

# Check current selection
menu_items = [d for d in ns_ctrl.descendants()
              if d.element_info.control_type == "MenuItem"]
if menu_items:
    current = menu_items[0].window_text() or ""
    print(f"  Current strategy: '{current}'")

    if strategy_name in current:
        print(f"  Already selected!")
    else:
        print(f"  Need to select '{strategy_name}' - opening picker...")
        menu_items[0].click_input()
        time.sleep(2)

        # Inspect ALL windows for the popup
        desktop = Desktop(backend="uia")
        print("\n  --- Strategy Picker Popup Inspection ---")
        found_popup = False
        for w in desktop.windows():
            try:
                cls = w.element_info.class_name or ""
                title = w.window_text() or ""
                # Look for WinForms popups or any new popup
                if "WindowsForms" in cls or (not title and cls not in ("ControlCenter", "")):
                    print(f"  Popup: [{cls}] title='{title}'")
                    found_popup = True
                    # Print all children
                    for d in w.descendants():
                        try:
                            dt = d.element_info.control_type or ""
                            dn = d.window_text() or ""
                            da = d.element_info.automation_id or ""
                            dc = d.element_info.class_name or ""
                            if dn or da:
                                print(f"    [{dt}] class='{dc}' aid='{da}' text='{dn}'")
                        except:
                            pass
            except:
                pass

        if not found_popup:
            print("  No popup found - listing all windows:")
            for w in desktop.windows():
                try:
                    cls = w.element_info.class_name or ""
                    title = w.window_text() or ""
                    print(f"    [{cls}] '{title}'")
                except:
                    pass

        # Try typing the strategy name (keyboard search)
        print(f"\n  Typing '{strategy_name}' in picker...")
        send_keys(strategy_name, with_spaces=True, pause=0.02)
        time.sleep(1)
        send_keys("{ENTER}")
        time.sleep(1)

        # Verify
        ns_ctrl2 = find_ctrl(sa, auto_id="NinjaScriptSelector", control_type="Custom")
        if ns_ctrl2:
            items2 = [d for d in ns_ctrl2.descendants()
                      if d.element_info.control_type == "MenuItem"]
            if items2:
                new_sel = items2[0].window_text() or ""
                print(f"  After selection: '{new_sel}'")
                if strategy_name not in new_sel:
                    print("  WARNING: Strategy may not have been selected correctly")

# Step 6: Configure and Run
print("\n[6/6] Configuring and running...")
config = load_config()
sa_config = config.get("strategyAnalyzer", {})

# Set instrument
instrument = sa_config.get("symbol", "")
if instrument:
    set_instrument(sa, instrument)
    time.sleep(0.5)

# Set bars period (60)
bar_val = sa_config.get("barsPeriod", "60 Minute").split(" ")[0]
print(f"  Bars period value: {bar_val}")
set_field_by_auto_id(sa, "BarsPeriodPropertyGridEditorPDEX_PDEX_Value", bar_val)
time.sleep(0.5)

# Set dates
start_date = format_date(sa_config.get("startDate", "2015-01-01"))
end_date = format_date(sa_config.get("endDate", "2025-12-31"))
print(f"  From: {start_date}")
print(f"  To:   {end_date}")
set_field_by_auto_id(sa, "NinjaScriptBasePropertyGridEditorPDEX_From", start_date)
time.sleep(0.5)
set_field_by_auto_id(sa, "NinjaScriptBasePropertyGridEditorPDEX_To", end_date)
time.sleep(0.5)

# Set slippage
slip = sa_config.get("slippage", 2)
set_field_by_auto_id(sa, "StrategyBasePropertyGridEditorPDEX_Slippage", str(slip))
time.sleep(0.5)

# Click Run
print("  Clicking Run...")
click_run(sa)
time.sleep(3)

# Wait for results
print("\n  Waiting for backtest results...")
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
        print(f"  Sharpe Ratio:  {perf.get('SharpeRatio', 0):.2f}")
        print(f"  Max Drawdown:  ${perf.get('MaxDrawdown', 0):,.2f}")
        print(f"  Avg Trade:     ${perf.get('AvgTrade', 0):,.2f}")
    print(f"\nCompleted in {time.time()-start_time:.1f}s")
    sys.exit(0)
else:
    print("FAILED: No results received. Check NT8 Strategy Analyzer.")
    sys.exit(1)
