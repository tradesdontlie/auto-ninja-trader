"""
Fast iteration: deploy, compile, set params, run.
SA resets bars period after compile - we set it via UI each run.
Brief focus steal (~2s) for compile + field setting, then minimize.
"""
import sys
import os
import time
import json
import shutil
import ctypes
import threading

sys.path.insert(0, r"C:\Users\Zeno\AI\NT8Bridge")

from pywinauto import Application, Desktop
from pywinauto.keyboard import send_keys

BRIDGE_ROOT = r"C:\Users\Zeno\AI\NT8Bridge"
RESULTS_DIR = os.path.join(BRIDGE_ROOT, "Results")
NT8_STRATEGIES = os.path.join(os.path.expanduser("~"), "Documents", "NinjaTrader 8", "bin", "Custom", "Strategies")

STRATEGY_NAME = "ReneBalkeGoldRangeBreakout"
STRATEGY_FILE = os.path.join(BRIDGE_ROOT, "Strategies", f"{STRATEGY_NAME}.cs")
BARS_PERIOD = "5"

user32 = ctypes.windll.user32
SW_MINIMIZE = 6
SW_RESTORE = 9
GW_HWNDPREV = 3
HWND_TOP = 0
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_SHOWWINDOW = 0x0040


def find_nt8():
    desktop = Desktop(backend="uia")
    for w in desktop.windows():
        try:
            if w.element_info.class_name == "ControlCenter":
                return Application(backend="uia").connect(process=w.element_info.process_id)
        except:
            pass
    raise RuntimeError("NT8 not found")


def get_win(app, substr):
    for w in app.windows():
        try:
            if substr in (w.window_text() or ""):
                return w
        except:
            pass
    return None


def find_ctrl(parent, auto_id):
    """Find first descendant matching automation_id."""
    for d in parent.descendants():
        try:
            if d.element_info.automation_id == auto_id:
                return d
        except:
            pass
    return None


def ensure_focused(win):
    """Restore and focus a window, return True if foreground matches."""
    hwnd = win.handle
    user32.ShowWindow(hwnd, SW_RESTORE)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.15)
    return user32.GetForegroundWindow() == hwnd


def minimize_all(app):
    for w in app.windows():
        try:
            user32.ShowWindow(w.handle, SW_MINIMIZE)
        except:
            pass


def select_strategy(sa, strategy_name):
    """
    Check if strategy is already selected. If so, skip.
    If not, use invoke() on the MenuItem (no physical click) to open the picker,
    then use invoke()/select() on the target item.
    """
    ns_ctrl = find_ctrl(sa, "NinjaScriptSelector")
    if not ns_ctrl:
        print("WARN: NinjaScriptSelector not found")
        return False

    # Find MenuItem showing current strategy name
    menu_items = [d for d in ns_ctrl.descendants()
                  if d.element_info.control_type == "MenuItem"]
    if not menu_items:
        print("WARN: No MenuItem in NinjaScriptSelector")
        return False

    current = menu_items[0].window_text() or ""
    if strategy_name in current:
        return True  # Already selected, skip

    # Use invoke() instead of click_input() to avoid physical mouse events
    try:
        menu_items[0].invoke()
    except Exception:
        # Some MenuItems don't support invoke; expand() is another option
        try:
            menu_items[0].expand()
        except Exception:
            # Last resort: use select() or click_input()
            menu_items[0].click_input()
    time.sleep(1.0)

    # Find strategy in popup (tree/list items)
    desktop = Desktop(backend="uia")
    for w in desktop.windows():
        try:
            for d in w.descendants():
                try:
                    txt = d.window_text() or ""
                    ctype = d.element_info.control_type
                    if txt == strategy_name and ctype in ("TreeItem", "ListItem", "MenuItem"):
                        try:
                            d.invoke()
                        except Exception:
                            try:
                                d.select()
                            except Exception:
                                d.click_input()
                        return True
                except:
                    pass
        except:
            pass

    # Fallback: type the name
    send_keys(strategy_name, with_spaces=True, pause=0.02)
    time.sleep(0.5)
    send_keys("{ENTER}")
    time.sleep(0.3)
    return True


def get_latest_result(since):
    if not os.path.exists(RESULTS_DIR):
        return None
    best = None
    for f in os.listdir(RESULTS_DIR):
        if f.startswith(STRATEGY_NAME) and f.endswith(".json") and "ERROR" not in f:
            p = os.path.join(RESULTS_DIR, f)
            if os.path.getmtime(p) > since:
                if not best or os.path.getmtime(p) > os.path.getmtime(best):
                    best = p
    return best


def main():
    t0 = time.time()

    # 1. Deploy
    shutil.copy2(STRATEGY_FILE, os.path.join(NT8_STRATEGIES, f"{STRATEGY_NAME}.cs"))

    # 2. Connect
    app = find_nt8()

    # 3. Compile (focus editor, F5, minimize)
    editor = get_win(app, "NinjaScript Editor")
    if not editor:
        print("ERROR: NinjaScript Editor not open")
        sys.exit(1)

    if not ensure_focused(editor):
        print("WARN: Editor may not be foreground")
    send_keys('{F5}')
    time.sleep(0.15)
    user32.ShowWindow(editor.handle, SW_MINIMIZE)
    time.sleep(12)  # Wait for compile

    # 4. Strategy Analyzer: select strategy + set bars period
    sa = get_win(app, "Strategy Analyzer")
    if not sa:
        print("ERROR: Strategy Analyzer not open")
        sys.exit(1)

    if not ensure_focused(sa):
        print("WARN: SA may not be foreground")

    # Select strategy (skips if already selected)
    select_strategy(sa, STRATEGY_NAME)
    time.sleep(0.3)

    # Set bars period (SA resets this after compile)
    bars_ctrl = find_ctrl(sa, "BarsPeriodPropertyGridEditorPDEX_PDEX_Value")
    if bars_ctrl:
        bars_ctrl.set_focus()
        time.sleep(0.1)
        # Verify SA is still foreground before sending keys
        if user32.GetForegroundWindow() == sa.handle:
            send_keys("^a{DELETE}" + BARS_PERIOD + "{TAB}")
        else:
            # Re-focus and retry
            ensure_focused(sa)
            bars_ctrl.set_focus()
            time.sleep(0.1)
            send_keys("^a{DELETE}" + BARS_PERIOD + "{TAB}")
        time.sleep(0.15)

    # 5. Click Run (invoke, no physical click)
    run_btn = find_ctrl(sa, "Run")
    if not run_btn:
        print("ERROR: Run button not found")
        sys.exit(1)
    run_btn.invoke()

    # 6. Minimize everything, keep minimizing for 10s
    time.sleep(0.3)
    minimize_all(app)

    def keep_min():
        end = time.time() + 10
        while time.time() < end:
            try:
                minimize_all(app)
            except:
                pass
            time.sleep(1)

    threading.Thread(target=keep_min, daemon=True).start()

    # 7. Wait for result JSON
    result = None
    deadline = time.time() + 300
    while time.time() < deadline:
        result = get_latest_result(t0)
        if result:
            time.sleep(0.5)
            s1 = os.path.getsize(result)
            time.sleep(0.3)
            s2 = os.path.getsize(result)
            if s1 == s2 and s1 > 50:
                break
            result = None
        time.sleep(1)

    elapsed = time.time() - t0

    if not result:
        print(f"NO RESULTS after {elapsed:.1f}s")
        sys.exit(1)

    with open(result) as f:
        data = json.load(f)

    perf = data.get("Performance", {})
    bp = data.get("BarsPeriod", "?")
    print(f"[{bp}] PF={perf.get('ProfitFactor',0):.3f} | "
          f"WR={perf.get('WinRate',0):.1f}% | "
          f"Trades={perf.get('TotalTrades',0)} | "
          f"Net=${perf.get('NetProfit',0):,.0f} | "
          f"DD=${perf.get('MaxDrawdown',0):,.0f} | "
          f"AvgW=${perf.get('AvgWinningTrade',0):,.0f} | "
          f"AvgL=${perf.get('AvgLosingTrade',0):,.0f} | "
          f"{elapsed:.1f}s")


if __name__ == "__main__":
    main()
