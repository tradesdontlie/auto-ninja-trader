"""Background iteration - no window focus stealing, just deploy and wait for results."""
import sys
import os
import time
import json
import shutil
import subprocess

BRIDGE_ROOT = r"C:\Users\Zeno\AI\NT8Bridge"
RESULTS_DIR = os.path.join(BRIDGE_ROOT, "Results")
NT8_STRATEGIES = os.path.join(os.path.expanduser("~"), "Documents", "NinjaTrader 8", "bin", "Custom", "Strategies")

STRATEGY_NAME = "GCIntradayBreakout"
STRATEGY_FILE = os.path.join(BRIDGE_ROOT, "Strategies", f"{STRATEGY_NAME}.cs")


def deploy():
    """Just copy file, no interaction."""
    shutil.copy2(STRATEGY_FILE, os.path.join(NT8_STRATEGIES, f"{STRATEGY_NAME}.cs"))


def trigger_compile_and_run():
    """Use a minimal script that doesn't focus windows."""
    script = """
import sys, os, time, shutil
sys.path.insert(0, r"C:\\Users\\Zeno\\AI\\NT8Bridge")

from pywinauto import Application, Desktop
from pywinauto.keyboard import send_keys

# Find NT8 without focusing
desktop = Desktop(backend="uia")
nt8_app = None
for w in desktop.windows():
    try:
        if w.element_info.class_name == "ControlCenter":
            nt8_app = Application(backend="uia").connect(process=w.element_info.process_id)
            break
    except:
        pass

if not nt8_app:
    print("NT8 not found")
    sys.exit(1)

# Find editor without focusing
editor = None
for w in nt8_app.windows():
    try:
        if "NinjaScript Editor" in (w.window_text() or ""):
            editor = w
            break
    except:
        pass

if editor:
    # Press F5 without bringing to front - use keyboard directly
    send_keys("{F5}")
    time.sleep(8)

# Find SA without focusing
sa = None
for w in nt8_app.windows():
    try:
        if "Strategy Analyzer" in (w.window_text() or ""):
            sa = w
            break
    except:
        pass

if sa:
    # Find and click Run button
    for d in sa.descendants():
        try:
            if d.element_info.automation_id == "Run" and d.element_info.control_type == "Button":
                d.click_input()
                break
        except:
            pass
    time.sleep(2)
"""

    # Write temp script
    temp_script = os.path.join(BRIDGE_ROOT, "_temp_trigger.py")
    with open(temp_script, "w") as f:
        f.write(script)

    # Run in background - don't wait, don't capture output
    subprocess.Popen([sys.executable, temp_script],
                     stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL,
                     creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    time.sleep(2)


def get_latest_result(since):
    """Poll for results without any GUI interaction."""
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

    # Step 1: Deploy
    print("[Deploying...]", end=" ", flush=True)
    deploy()
    print("OK")

    # Step 2: Trigger compile + run (background)
    print("[Triggering compile...]", end=" ", flush=True)
    trigger_compile_and_run()
    print("OK")

    # Step 3: Wait for results - quiet polling
    print("[Backtesting...", end=" ", flush=True)
    deadline = time.time() + 180  # 3 min timeout
    result = None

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

        elapsed = int(time.time() - t0)
        print(f"{elapsed}s", end=" ", flush=True)
        time.sleep(2)

    print("]")

    if not result:
        print("TIMEOUT - no results")
        sys.exit(1)

    # Step 4: Display results
    with open(result) as f:
        data = json.load(f)

    perf = data.get("Performance", {})
    print(f"\nPF={perf.get('ProfitFactor',0):.3f} | "
          f"WR={perf.get('WinRate',0):.1f}% | "
          f"Trades={perf.get('TotalTrades',0)} | "
          f"Net=${perf.get('NetProfit',0):,.0f} | "
          f"DD=${perf.get('MaxDrawdown',0):,.0f} | "
          f"AvgW=${perf.get('AvgWinningTrade',0):,.0f} | "
          f"AvgL=${perf.get('AvgLosingTrade',0):,.0f}")


if __name__ == "__main__":
    main()
