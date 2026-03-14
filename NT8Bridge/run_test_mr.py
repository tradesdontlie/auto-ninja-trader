"""Select TestMeanReversion and run backtest: NQ 60-min from 2015."""
import sys
import time
import json

sys.path.insert(0, r"C:\Users\Zeno\AI\NT8Bridge")

from nt8_auto import (
    connect_nt8, get_or_open_strategy_analyzer, focus, find_ctrl,
    set_field_by_auto_id, set_instrument, click_run,
    wait_for_backtest_completion
)
from pywinauto.keyboard import send_keys

strategy_name = "TestMeanReversion"
start_time = time.time()

print("=" * 60)
print(f"BACKTEST: {strategy_name} | NQ 60-min | 2015-2025")
print("=" * 60)

app = connect_nt8()
sa = get_or_open_strategy_analyzer(app)
focus(sa)
time.sleep(1)

# Step 1: Select TestMeanReversion from picker
print("\n[1] Selecting strategy...")
ns_ctrl = find_ctrl(sa, auto_id="NinjaScriptSelector", control_type="Custom")
menu_items = [d for d in ns_ctrl.descendants() if d.element_info.control_type == "MenuItem"]
current = menu_items[0].window_text() or ""
print(f"  Current: {current}")

if strategy_name not in current:
    menu_items[0].click_input()
    time.sleep(2)
    # Find TestMeanReversion MenuItem in SA descendants
    clicked = False
    for d in sa.descendants():
        try:
            if d.element_info.control_type == "MenuItem":
                txt = d.window_text() or ""
                if txt == strategy_name:
                    d.click_input()
                    clicked = True
                    print(f"  Clicked: {txt}")
                    break
        except:
            pass
    if not clicked:
        print("  ERROR: Could not click TestMeanReversion")
        sys.exit(1)
    time.sleep(2)

    # Verify
    ns_ctrl2 = find_ctrl(sa, auto_id="NinjaScriptSelector", control_type="Custom")
    items2 = [d for d in ns_ctrl2.descendants() if d.element_info.control_type == "MenuItem"]
    new_sel = items2[0].window_text() or ""
    print(f"  Now selected: {new_sel}")
else:
    print("  Already selected.")

# Step 2: Set instrument
print("\n[2] Setting instrument to NQ 03-26...")
set_instrument(sa, "NQ 03-26")
time.sleep(1)

# Step 3: Set bars period to 60
print("\n[3] Setting bars period to 60...")
set_field_by_auto_id(sa, "BarsPeriodPropertyGridEditorPDEX_PDEX_Value", "60")
time.sleep(0.5)

# Step 4: Set dates
print("\n[4] Setting date range 2015-2025...")
set_field_by_auto_id(sa, "NinjaScriptBasePropertyGridEditorPDEX_From", "01/01/2015")
time.sleep(0.5)
set_field_by_auto_id(sa, "NinjaScriptBasePropertyGridEditorPDEX_To", "12/31/2025")
time.sleep(0.5)

# Step 5: Run
print("\n[5] Clicking Run...")
click_run(sa)
time.sleep(3)

# Step 6: Wait for results
print("\n[6] Waiting for results...")
result_path = wait_for_backtest_completion(strategy_name, start_time, timeout=300)

if result_path:
    with open(result_path, "r") as f:
        results = json.loads(f.read())
    print("\n" + "=" * 60)
    print(f"RESULT: {result_path}")
    print("=" * 60)
    if "Performance" in results:
        perf = results["Performance"]
        print(f"  Net Profit:    ${perf.get('NetProfit', 0):,.2f}")
        print(f"  Total Trades:  {perf.get('TotalTrades', 0)}")
        print(f"  Win Rate:      {perf.get('WinRate', 0):.1f}%")
        print(f"  Profit Factor: {perf.get('ProfitFactor', 0):.2f}")
        print(f"  Sharpe Ratio:  {perf.get('SharpeRatio', 0):.2f}")
        print(f"  Max Drawdown:  ${perf.get('MaxDrawdown', 0):,.2f}")
        print(f"  Avg Trade:     ${perf.get('AvgTrade', 0):,.2f}")
    print(f"\nDone in {time.time()-start_time:.1f}s")
else:
    print("FAILED: No results. Check NT8 Strategy Analyzer.")
    sys.exit(1)
