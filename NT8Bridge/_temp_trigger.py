
import sys, os, time, shutil
sys.path.insert(0, r"C:\Users\Zeno\AI\NT8Bridge")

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
