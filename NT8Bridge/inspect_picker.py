"""Inspect the strategy picker popup in detail."""
import sys
import time

sys.path.insert(0, r"C:\Users\Zeno\AI\NT8Bridge")

from nt8_auto import connect_nt8, get_or_open_strategy_analyzer, focus, find_ctrl
from pywinauto import Desktop
from pywinauto.keyboard import send_keys

app = connect_nt8()
sa = get_or_open_strategy_analyzer(app)
focus(sa)
time.sleep(1)

# Get SA descendants BEFORE clicking
print("=== Getting SA state BEFORE click ===")
before_ids = set()
for d in sa.descendants():
    try:
        aid = d.element_info.automation_id or ""
        ctype = d.element_info.control_type or ""
        name = d.window_text() or ""
        key = f"{ctype}|{aid}|{name}"
        before_ids.add(key)
    except:
        pass
print(f"  {len(before_ids)} controls in SA before click")

# Click the NinjaScriptSelector MenuItem
ns_ctrl = find_ctrl(sa, auto_id="NinjaScriptSelector", control_type="Custom")
if not ns_ctrl:
    print("ERROR: NinjaScriptSelector not found")
    sys.exit(1)

menu_items = [d for d in ns_ctrl.descendants()
              if d.element_info.control_type == "MenuItem"]
if not menu_items:
    print("ERROR: No MenuItem in NinjaScriptSelector")
    sys.exit(1)

current = menu_items[0].window_text() or ""
print(f"\nCurrent strategy: '{current}'")
print("\nClicking to open picker...")
menu_items[0].click_input()
time.sleep(2)

# Get SA descendants AFTER clicking - find NEW elements
print("\n=== NEW controls in SA AFTER click ===")
new_controls = []
for d in sa.descendants():
    try:
        aid = d.element_info.automation_id or ""
        ctype = d.element_info.control_type or ""
        name = d.window_text() or ""
        key = f"{ctype}|{aid}|{name}"
        if key not in before_ids:
            new_controls.append((ctype, aid, name, d.element_info.class_name or ""))
    except:
        pass

print(f"  {len(new_controls)} NEW controls found:")
for ctype, aid, name, cls in new_controls[:50]:
    print(f"    [{ctype}] class='{cls}' aid='{aid}' text='{name}'")

# Also search for ANY element with "Test" or "Mean" or "Reversion" in text
print("\n=== Searching ALL windows for 'TestMeanReversion' ===")
desktop = Desktop(backend="uia")
for w in desktop.windows():
    try:
        for d in w.descendants():
            try:
                txt = d.window_text() or ""
                if "TestMean" in txt or "MeanReversion" in txt:
                    ctype = d.element_info.control_type or ""
                    aid = d.element_info.automation_id or ""
                    cls = d.element_info.class_name or ""
                    print(f"  FOUND: [{ctype}] class='{cls}' aid='{aid}' text='{txt}'")
                    print(f"    In window: '{w.window_text() or w.element_info.class_name}'")
            except:
                pass
    except:
        pass

# Search for TreeItem or ListItem elements in any window
print("\n=== TreeItem/ListItem elements across all windows ===")
for w in desktop.windows():
    try:
        items = []
        for d in w.descendants():
            try:
                ctype = d.element_info.control_type or ""
                if ctype in ("TreeItem", "ListItem"):
                    txt = d.window_text() or ""
                    items.append(txt)
            except:
                pass
        if items:
            wname = w.window_text() or w.element_info.class_name or "unknown"
            print(f"  Window '{wname}': {len(items)} items")
            for item in items[:20]:
                print(f"    - '{item}'")
    except:
        pass

# Close the popup by pressing Escape
print("\nClosing picker (Escape)...")
send_keys("{ESCAPE}")
time.sleep(0.5)
print("Done.")
