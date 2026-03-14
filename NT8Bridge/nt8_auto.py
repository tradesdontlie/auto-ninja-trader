"""
NT8 GUI Automation via pywinauto (calibrated to actual NT8 control IDs)
Drives NinjaTrader 8's Strategy Analyzer for autonomous backtesting.

Uses WindowSpecification objects (app.window()) for child_window() support.
"""

import os
import sys
import time
import json
import shutil
import logging
from datetime import datetime
from pathlib import Path
from functools import wraps

import ctypes
from pywinauto import Application, Desktop
from pywinauto.keyboard import send_keys as _raw_send_keys

# Paths
BRIDGE_ROOT = os.path.dirname(os.path.abspath(__file__))
STRATEGIES_DIR = os.path.join(BRIDGE_ROOT, "Strategies")
RESULTS_DIR = os.path.join(BRIDGE_ROOT, "Results")
CONFIG_PATH = os.path.join(BRIDGE_ROOT, "Config", "config.json")
LOG_DIR = os.path.join(BRIDGE_ROOT, "Logs")
COMPILE_SIGNAL = os.path.join(LOG_DIR, "compile_status.signal")
def _find_nt8_documents():
    """Find NinjaTrader 8 documents folder (handles OneDrive redirect)."""
    home = os.path.expanduser("~")
    candidates = [
        os.path.join(home, "OneDrive", "Documents", "NinjaTrader 8"),
        os.path.join(home, "Documents", "NinjaTrader 8"),
    ]
    for path in candidates:
        if os.path.isdir(path):
            return path
    return candidates[-1]  # fallback to standard

_NT8_DOCS = _find_nt8_documents()
NT8_STRATEGIES = os.path.join(_NT8_DOCS, "bin", "Custom", "Strategies")
NT8_ADDONS = os.path.join(_NT8_DOCS, "bin", "Custom", "AddOns")

# Logging
os.makedirs(LOG_DIR, exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, f"auto_{datetime.now():%Y%m%d_%H%M%S}.log")),
        logging.StreamHandler(sys.stdout)
    ]
)
log = logging.getLogger("NT8Auto")


_user32 = ctypes.windll.user32


# ============================================================
# Cached Window Handles
# ============================================================

_cache = {
    "app": None,
    "app_pid": None,
    "desktop": None,
    "desktop_time": 0,
    "sa": None,
    "sa_time": 0,
    "editor": None,
    "editor_time": 0,
}

_CACHE_TTL = 30  # seconds before re-validating cached handles


def _get_desktop():
    """Get a cached Desktop instance (re-created every _CACHE_TTL seconds)."""
    now = time.time()
    if _cache["desktop"] is None or (now - _cache["desktop_time"]) > _CACHE_TTL:
        _cache["desktop"] = Desktop(backend="uia")
        _cache["desktop_time"] = now
    return _cache["desktop"]


def _is_handle_alive(wrapper):
    """Check if a cached window handle is still valid."""
    if wrapper is None:
        return False
    try:
        wrapper.window_text()
        return True
    except Exception:
        return False


def _get_cached_window(app, key, title_substr):
    """Get a cached window handle, refreshing if stale."""
    now = time.time()
    w = _cache.get(key)
    if w and (now - _cache.get(f"{key}_time", 0)) < _CACHE_TTL and _is_handle_alive(w):
        return w
    w = get_window_wrapper(app, title_substr)
    if w:
        _cache[key] = w
        _cache[f"{key}_time"] = now
    return w


def invalidate_cache():
    """Clear all cached handles (call after NT8 restart, etc.)."""
    _cache.update(app=None, app_pid=None, desktop=None, desktop_time=0,
                  sa=None, sa_time=0, editor=None, editor_time=0)


# ============================================================
# Retry Decorator
# ============================================================

def _retry(max_attempts=2, delay=0.3):
    """Retry decorator for transient UI failures."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            last_exc = None
            for attempt in range(1, max_attempts + 1):
                try:
                    return fn(*args, **kwargs)
                except Exception as e:
                    last_exc = e
                    if attempt < max_attempts:
                        log.debug(f"{fn.__name__} attempt {attempt} failed: {e}, retrying...")
                        time.sleep(delay)
                    else:
                        log.warning(f"{fn.__name__} failed after {max_attempts} attempts: {e}")
                        raise
            raise last_exc
        return wrapper
    return decorator


# ============================================================
# Polling Helper
# ============================================================

def _poll(predicate, timeout, interval=0.5, desc="condition"):
    """Poll until predicate() returns a truthy value, or timeout."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(interval)
    log.debug(f"Poll timed out waiting for {desc} after {timeout}s")
    return None


def ensure_foreground(wrapper):
    """Verify wrapper's window is the foreground window, force it if not. Returns True if successful."""
    hwnd = wrapper.handle
    if _user32.GetForegroundWindow() == hwnd:
        return True
    try:
        wrapper.set_focus()
        time.sleep(0.1)
    except Exception as e:
        log.debug(f"ensure_foreground set_focus failed: {e}")
        try:
            wrapper.restore()
            wrapper.set_focus()
            time.sleep(0.1)
        except Exception as e2:
            log.debug(f"ensure_foreground restore failed: {e2}")
    return _user32.GetForegroundWindow() == hwnd


def safe_send_keys(keys, target_wrapper, retries=2, **kwargs):
    """Send keys only after verifying target window is in the foreground.
    Raises RuntimeError if the window cannot be brought to foreground."""
    for attempt in range(retries + 1):
        if ensure_foreground(target_wrapper):
            _raw_send_keys(keys, **kwargs)
            return True
        if attempt < retries:
            log.warning(f"Target window not foreground (attempt {attempt+1}), refocusing...")
            time.sleep(0.2)
    raise RuntimeError(
        f"Cannot send keys: target window not foreground after {retries+1} attempts. "
        f"Aborting to prevent keystrokes going to wrong window."
    )


# ============================================================
# Helper: find control by automation_id in a UIAWrapper tree
# ============================================================

def find_ctrl(parent_wrapper, auto_id=None, control_type=None, name=None, first=True):
    """
    Search descendants of a UIAWrapper for matching controls.
    Returns first match (or list if first=False).
    """
    results = []
    try:
        for d in parent_wrapper.descendants():
            try:
                aid = d.element_info.automation_id or ""
                ctype = d.element_info.control_type or ""
                cname = d.element_info.name or ""

                match = True
                if auto_id and aid != auto_id:
                    match = False
                if control_type and ctype != control_type:
                    match = False
                if name and name not in cname:
                    match = False

                if match:
                    if first:
                        return d
                    results.append(d)
            except Exception as e:
                log.debug(f"find_ctrl descendant error: {e}")
    except Exception as e:
        log.debug(f"find_ctrl iteration error: {e}")
    return results if not first else None


# ============================================================
# NT8 Connection
# ============================================================

def find_nt8_pid():
    """Find NT8 process ID."""
    desktop = _get_desktop()
    for w in desktop.windows():
        try:
            cls = w.element_info.class_name
            if cls == "ControlCenter":
                return w.element_info.process_id
        except Exception as e:
            log.debug(f"find_nt8_pid scan error: {e}")
    # Fallback: look for NT8 windows by title
    for w in desktop.windows():
        try:
            title = w.window_text() or ""
            if "NinjaScript Editor" in title or "Strategy Analyzer" in title:
                return w.element_info.process_id
        except Exception as e:
            log.debug(f"find_nt8_pid fallback scan error: {e}")
    return None


def connect_nt8():
    """Connect to running NinjaTrader 8 (cached)."""
    # Return cached connection if still valid
    if _cache["app"] and _cache["app_pid"]:
        try:
            _cache["app"].windows()
            return _cache["app"]
        except Exception:
            log.debug("Cached NT8 connection stale, reconnecting...")
            _cache["app"] = None
            _cache["app_pid"] = None

    log.info("Connecting to NinjaTrader 8...")
    pid = find_nt8_pid()
    if not pid:
        raise RuntimeError("NinjaTrader 8 not found. Is it running?")
    app = Application(backend="uia").connect(process=pid)
    _cache["app"] = app
    _cache["app_pid"] = pid
    log.info(f"Connected to NT8 (PID={pid})")
    return app


# ============================================================
# File Deployment
# ============================================================

def deploy_strategy(strategy_path):
    """Copy strategy .cs to NT8 Strategies folder."""
    filename = os.path.basename(strategy_path)
    dest = os.path.join(NT8_STRATEGIES, filename)
    shutil.copy2(strategy_path, dest)
    log.info(f"Deployed: {filename} -> {dest}")
    return dest


def ensure_addon_deployed():
    """Ensure BacktestBridge.cs (reporter) is in AddOns."""
    src = os.path.join(BRIDGE_ROOT, "BacktestBridge.cs")
    dest = os.path.join(NT8_ADDONS, "BacktestBridge.cs")
    if os.path.exists(src):
        if not os.path.exists(dest) or os.path.getmtime(src) > os.path.getmtime(dest):
            shutil.copy2(src, dest)
            log.info("BacktestBridge addon deployed/updated.")
        else:
            log.info("BacktestBridge addon up to date.")


def load_config():
    with open(CONFIG_PATH, "r") as f:
        return json.load(f)


# ============================================================
# Window Management
# ============================================================

def get_window_wrapper(app, title_substr):
    """Get a UIAWrapper for a window containing title_substr."""
    for w in app.windows():
        try:
            if title_substr in (w.window_text() or ""):
                return w
        except Exception as e:
            log.debug(f"get_window_wrapper error: {e}")
    return None


def wait_for_window_wrapper(app, title_substr, timeout=15):
    """Wait for window and return UIAWrapper."""
    return _poll(
        lambda: get_window_wrapper(app, title_substr),
        timeout=timeout, interval=0.3,
        desc=f"window '{title_substr}'"
    )


def focus(wrapper):
    """Bring window to foreground."""
    try:
        wrapper.set_focus()
        time.sleep(0.1)
    except Exception as e:
        log.debug(f"focus set_focus failed: {e}")
        try:
            wrapper.restore()
            wrapper.set_focus()
            time.sleep(0.1)
        except Exception as e2:
            log.debug(f"focus restore+set_focus failed: {e2}")


# ============================================================
# Compilation
# ============================================================

def _check_compile_signal():
    """Check compile signal file written by BacktestBridge C# addon.
    Signal format: {"status": "compiled"|"compiling", "timestamp": "...", "success": true|false}
    Returns "success", "error", "compiling", or None."""
    if not os.path.exists(COMPILE_SIGNAL):
        return None
    try:
        with open(COMPILE_SIGNAL, "r") as f:
            content = f.read().strip()
        if not content:
            return None
        signal = json.loads(content)
        status = signal.get("status", "")
        if status == "compiled":
            if signal.get("success"):
                log.info(f"Compile signal: SUCCESS (at {signal.get('timestamp', '?')})")
                return "success"
            else:
                error_msg = signal.get("error", "unknown error")
                log.error(f"Compile signal: FAILED - {error_msg}")
                return "error"
        elif status == "compiling":
            return "compiling"
        else:
            log.debug(f"Compile signal: unknown status '{status}'")
            return None
    except (json.JSONDecodeError, IOError) as e:
        log.debug(f"Error reading compile signal: {e}")
    return None


def _poll_compile_completion(app, editor, timeout):
    """
    Adaptively wait for compilation to finish.
    Polls signal file first, falls back to editor UI change detection.
    """
    # Delete stale signal file before starting
    if os.path.exists(COMPILE_SIGNAL):
        try:
            os.remove(COMPILE_SIGNAL)
        except Exception as e:
            log.debug(f"Could not remove stale signal: {e}")

    deadline = time.time() + timeout
    initial_desc_count = 0
    try:
        initial_desc_count = len(list(editor.descendants()))
    except Exception as e:
        log.debug(f"Could not get initial descendant count: {e}")

    settled_since = None
    while time.time() < deadline:
        # Strategy 1: Check for signal file from C# addon
        signal = _check_compile_signal()
        if signal == "success":
            return True
        if signal == "error":
            return False

        # Strategy 2: Check if editor UI changed (compile activity)
        try:
            current_count = len(list(editor.descendants()))
            if initial_desc_count > 0 and current_count != initial_desc_count:
                if settled_since is None:
                    settled_since = time.time()
                elif time.time() - settled_since > 1.0:
                    log.info(f"Editor UI stabilized (descendants {initial_desc_count}->{current_count})")
                    return True
            else:
                settled_since = None
        except Exception as e:
            log.debug(f"Descendant check error: {e}")

        # Strategy 3: Check for error dialogs
        for w in app.windows():
            try:
                title = w.window_text() or ""
                if "error" in title.lower():
                    log.error(f"Compile error dialog: {title}")
                    return False
            except Exception as e:
                log.debug(f"Error dialog check: {e}")

        time.sleep(0.5)

    log.warning(f"Compile poll timed out after {timeout}s — treating as failure")
    return False


def compile_scripts(app, config=None):
    """Open NinjaScript Editor and press F5 with adaptive wait."""
    log.info("--- COMPILE STEP ---")

    cfg = config or load_config()
    compile_timeout = cfg.get("automation", {}).get("compileWaitSeconds", 15)

    editor = _get_cached_window(app, "editor", "NinjaScript Editor")
    if not editor:
        log.info("Opening NinjaScript Editor...")
        cc = None
        for w in app.windows():
            if w.element_info.class_name == "ControlCenter":
                cc = w
                break
        if cc:
            focus(cc)
            time.sleep(0.15)
            safe_send_keys("%n", cc)  # Alt+N for New menu
            time.sleep(0.3)
            desktop = _get_desktop()
            for w in desktop.windows():
                try:
                    for item in w.descendants():
                        if "NinjaScript Editor" in (item.window_text() or ""):
                            if item.element_info.control_type == "MenuItem":
                                item.click_input()
                                break
                except Exception as e:
                    log.debug(f"Menu search error: {e}")

        editor = wait_for_window_wrapper(app, "NinjaScript Editor", timeout=10)
        if editor:
            _cache["editor"] = editor
            _cache["editor_time"] = time.time()

    if not editor:
        log.error("Could not find/open NinjaScript Editor")
        return (False, [{"error": "Could not find/open NinjaScript Editor"}])

    focus(editor)
    time.sleep(0.15)

    log.info(f"Pressing F5 to compile (timeout={compile_timeout}s)...")
    safe_send_keys("{F5}", editor)

    # Adaptive wait instead of blind sleep(12)
    result = _poll_compile_completion(app, editor, compile_timeout)

    # Re-fetch editor handle (may have changed during compile)
    editor = get_window_wrapper(app, "NinjaScript Editor")
    if editor:
        _cache["editor"] = editor
        _cache["editor_time"] = time.time()

    # Always check for compile errors — the poll's UI stabilization strategy
    # can't distinguish success from failure (descendant count changes either way)
    errors = read_compile_errors(editor) if editor else []

    if not result or errors:
        for err in errors:
            log.error(f"  {err.get('file', '?')}:{err.get('line', '?')}:{err.get('column', '?')} "
                      f"[{err.get('code', '')}] {err.get('error', '')}")
        log.error("Compilation failed")
        return (False, errors)

    log.info("Compilation complete.")
    return (True, [])


def read_compile_errors(editor):
    """Read compile errors from NinjaScript Editor's gridErrors DataGrid.
    Returns list of dicts: [{"file": str, "error": str, "code": str, "line": str, "column": str}]
    Returns empty list if no errors or grid not found.
    """
    try:
        grid = find_ctrl(editor, auto_id="gridErrors")
        if not grid:
            return []

        # Error cells are Custom controls with automation IDs like:
        #   RecordRow0_NinjaScript File, RecordRow0_Error, RecordRow0_Code, etc.
        # Collect them into a dict keyed by row number.
        column_map = {
            "NinjaScript File": "file",
            "Error": "error",
            "Code": "code",
            "Line": "line",
            "Column": "column",
        }
        rows = {}
        for child in grid.descendants():
            try:
                aid = child.element_info.automation_id or ""
                if not aid.startswith("RecordRow"):
                    continue
                # Parse "RecordRow0_Error" -> row_num=0, col_name="Error"
                rest = aid[len("RecordRow"):]
                sep = rest.find("_")
                if sep < 0:
                    continue
                row_num = int(rest[:sep])
                col_name = rest[sep + 1:]
                field = column_map.get(col_name)
                if not field:
                    continue
                txt = child.window_text() or ""
                rows.setdefault(row_num, {})[field] = txt
            except Exception:
                pass

        if not rows:
            return []

        # Return rows sorted by row number
        errors = []
        for row_num in sorted(rows.keys()):
            row = rows[row_num]
            if row.get("error") or row.get("file"):
                errors.append({
                    "file": row.get("file", ""),
                    "error": row.get("error", ""),
                    "code": row.get("code", ""),
                    "line": row.get("line", ""),
                    "column": row.get("column", ""),
                })

        return errors
    except Exception as e:
        log.debug(f"read_compile_errors failed: {e}")
        return []


# ============================================================
# Strategy Analyzer
# ============================================================

def get_or_open_strategy_analyzer(app):
    """Get existing SA window or open a new one. Returns UIAWrapper."""
    sa = _get_cached_window(app, "sa", "Strategy Analyzer")
    if sa:
        log.info("Strategy Analyzer already open.")
        focus(sa)
        return sa

    log.info("Opening Strategy Analyzer...")
    cc = None
    for w in app.windows():
        if w.element_info.class_name == "ControlCenter":
            cc = w
            focus(w)
            break
    time.sleep(0.15)
    if cc:
        safe_send_keys("%n", cc)
    time.sleep(0.3)
    desktop = _get_desktop()
    for w in desktop.windows():
        try:
            for item in w.descendants():
                if "Strategy Analyzer" in (item.window_text() or ""):
                    if item.element_info.control_type == "MenuItem":
                        item.click_input()
                        break
        except Exception as e:
            log.debug(f"Menu search error: {e}")

    sa = wait_for_window_wrapper(app, "Strategy Analyzer", timeout=10)
    if not sa:
        raise RuntimeError("Could not open Strategy Analyzer")
    _cache["sa"] = sa
    _cache["sa_time"] = time.time()
    focus(sa)
    return sa


@_retry(max_attempts=2, delay=0.5)
def select_strategy(sa, strategy_name):
    """Click the NinjaScriptSelector and pick the strategy."""
    log.info(f"Selecting strategy: {strategy_name}")

    # Find the NinjaScriptSelector custom control
    ns_ctrl = find_ctrl(sa, auto_id="NinjaScriptSelector", control_type="Custom")
    if not ns_ctrl:
        raise RuntimeError("NinjaScriptSelector not found")

    # Find the MenuItem inside (shows current strategy name)
    menu_items = [d for d in ns_ctrl.descendants()
                  if d.element_info.control_type == "MenuItem"]
    if not menu_items:
        raise RuntimeError("No MenuItem in NinjaScriptSelector")

    # Always force fresh selection to pick up new SetDefaults parameter values.
    # If strategy is already selected, switch to a dummy first then back.
    current = menu_items[0].window_text() or ""
    if strategy_name in current:
        log.info(f"Strategy already selected: '{current}' — forcing re-selection to pick up new defaults")
        # Click to open picker, select SampleMACrossOver as dummy
        menu_items[0].click_input()
        time.sleep(0.5)
        desktop = _get_desktop()
        for w in desktop.windows():
            try:
                for d in w.descendants():
                    try:
                        txt = d.window_text() or ""
                        ctype = d.element_info.control_type
                        if txt == "SampleMACrossOver" and ctype in ("TreeItem", "ListItem", "MenuItem"):
                            d.click_input()
                            log.info(f"Switched to dummy strategy: {txt}")
                            break
                    except Exception:
                        pass
            except Exception:
                pass
        time.sleep(0.5)
        # Re-find selector for the real selection
        ns_ctrl = find_ctrl(sa, auto_id="NinjaScriptSelector", control_type="Custom")
        menu_items = [d for d in ns_ctrl.descendants()
                      if d.element_info.control_type == "MenuItem"]

    # Click to open the strategy picker popup
    menu_items[0].click_input()
    time.sleep(0.5)

    # Search for the strategy in any popup window
    clicked = False
    desktop = _get_desktop()
    for w in desktop.windows():
        try:
            for d in w.descendants():
                try:
                    txt = d.window_text() or ""
                    ctype = d.element_info.control_type
                    if txt == strategy_name and ctype in ("TreeItem", "ListItem", "MenuItem"):
                        d.click_input()
                        clicked = True
                        log.info(f"Clicked [{ctype}] '{txt}'")
                        break
                except Exception as e:
                    log.debug(f"Strategy picker item error: {e}")
            if clicked:
                break
        except Exception as e:
            log.debug(f"Strategy picker window error: {e}")

    if not clicked:
        # Fallback: type the name if there's a search/filter box
        log.info("Trying keyboard search in strategy picker...")
        safe_send_keys(strategy_name, sa, with_spaces=True, pause=0.02)
        time.sleep(0.3)
        safe_send_keys("{ENTER}", sa)
        time.sleep(0.15)
        safe_send_keys("{ENTER}", sa)
        clicked = True

    time.sleep(0.3)

    # Verify selection
    ns_ctrl2 = find_ctrl(sa, auto_id="NinjaScriptSelector", control_type="Custom")
    if ns_ctrl2:
        items2 = [d for d in ns_ctrl2.descendants()
                  if d.element_info.control_type == "MenuItem"]
        if items2:
            current = items2[0].window_text() or ""
            log.info(f"Current strategy after selection: '{current}'")
            if strategy_name in current:
                return True

    return clicked


@_retry(max_attempts=2, delay=0.3)
def set_field_by_auto_id(sa, auto_id, value):
    """Set an Edit field value by automation ID. Uses set_edit_text when possible."""
    ctrl = find_ctrl(sa, auto_id=auto_id)
    if not ctrl:
        log.warning(f"Control not found: {auto_id}")
        return False
    # Prefer set_edit_text (no focus/keyboard required)
    try:
        ctrl.set_edit_text(str(value))
        time.sleep(0.15)
        return True
    except Exception:
        pass
    # Fallback: click and type with foreground check
    ctrl.click_input()
    time.sleep(0.1)
    safe_send_keys("^a", sa)
    safe_send_keys(str(value), sa, with_spaces=True, pause=0.02)
    safe_send_keys("{TAB}", sa)
    time.sleep(0.15)
    return True


def set_instrument(sa, instrument):
    """Set instrument via InstrumentSelector Edit."""
    log.info(f"Setting instrument: {instrument}")
    try:
        # Find the first InstrumentSelector
        inst_ctrl = find_ctrl(sa, auto_id="InstrumentSelector", control_type="Custom")
        if not inst_ctrl:
            log.warning("InstrumentSelector not found")
            return

        # Find the Edit inside it
        edits = [d for d in inst_ctrl.descendants()
                 if d.element_info.control_type == "Edit"]
        if edits:
            # Prefer set_edit_text (no focus/keyboard required)
            try:
                edits[0].set_edit_text(instrument)
            except Exception:
                edits[0].click_input()
                time.sleep(0.15)
                safe_send_keys("^a", sa)
                safe_send_keys(instrument, sa, with_spaces=True, pause=0.02)
            time.sleep(0.15)
            safe_send_keys("{ENTER}", sa)
            time.sleep(0.3)
            # Verify instrument was accepted by reading back the Edit value
            try:
                actual = edits[0].window_text() or ""
                if instrument.lower() not in actual.lower():
                    log.warning(f"Instrument verification mismatch: expected '{instrument}', got '{actual}'")
                else:
                    log.info(f"Instrument verified: {actual}")
            except Exception as ve:
                log.debug(f"Instrument verification read failed: {ve}")
            log.info(f"Instrument set: {instrument}")
        else:
            log.warning("No Edit in InstrumentSelector")
    except Exception as e:
        log.error(f"Set instrument failed: {e}")


def configure_strategy_analyzer(sa, strategy_name, config):
    """Configure Strategy Analyzer from config."""
    log.info("--- CONFIGURE STEP ---")
    sa_config = config.get("strategyAnalyzer", {})
    focus(sa)
    time.sleep(0.1)

    # 1. Select strategy (most important)
    select_strategy(sa, strategy_name)
    time.sleep(0.2)

    # 2. Set instrument
    instrument = sa_config.get("symbol", "")
    if instrument:
        set_instrument(sa, instrument)

    # 3. Set bars period (type + value)
    bars = sa_config.get("barsPeriod", "30 Minute")
    parts = bars.split(" ", 1) if " " in bars else [bars, "Minute"]
    bar_val = parts[0]
    bar_type = parts[1] if len(parts) > 1 else "Minute"
    log.info(f"Setting bars period: {bar_val} {bar_type}")
    # Set type first (Minute/Day/Tick etc.)
    set_field_by_auto_id(sa, "BarsPeriodPropertyGridEditorPDEX_PDEX_BarsPeriodType", bar_type)
    time.sleep(0.1)
    # Then set value
    set_field_by_auto_id(sa, "BarsPeriodPropertyGridEditorPDEX_PDEX_Value", bar_val)

    # 4. Set dates
    start = sa_config.get("startDate", "")
    end = sa_config.get("endDate", "")
    if start:
        log.info(f"Setting From: {format_date(start)}")
        set_field_by_auto_id(sa, "NinjaScriptBasePropertyGridEditorPDEX_From", format_date(start))
    if end:
        log.info(f"Setting To: {format_date(end)}")
        set_field_by_auto_id(sa, "NinjaScriptBasePropertyGridEditorPDEX_To", format_date(end))

    # 5. Set slippage
    slip = sa_config.get("slippage", "")
    if slip:
        log.info(f"Setting slippage: {slip}")
        set_field_by_auto_id(sa, "StrategyBasePropertyGridEditorPDEX_Slippage", slip)

    # 6. Commission template — skip to avoid blind keystrokes selecting wrong template.
    #    User should set commission template manually in SA.
    #    The config "commission" value is for reference only.
    log.info("Commission template: skipped (set manually in SA)")

    # 7. Set strategy-specific parameters via property grid
    params = config.get("strategyParameters", {})
    if params:
        log.info(f"Setting {len(params)} strategy parameter(s)...")
        for param_name, param_val in params.items():
            aid = f"{strategy_name}PropertyGridEditorPDEX_{param_name}"
            log.info(f"  {param_name} = {param_val}")
            set_field_by_auto_id(sa, aid, str(param_val))
            time.sleep(0.1)
    else:
        log.info("No strategy parameter overrides in config.")

    log.info("Configuration complete.")


@_retry(max_attempts=2, delay=0.5)
def click_run(sa):
    """Click the Run button."""
    log.info("--- RUN STEP ---")
    focus(sa)
    time.sleep(0.15)

    # Find Run button by auto_id
    run_btn = find_ctrl(sa, auto_id="Run", control_type="Button")
    if run_btn:
        run_btn.click_input()
        log.info("Run button clicked.")
        return

    # Fallback: find by name
    run_btn = find_ctrl(sa, name="Run", control_type="Button")
    if run_btn:
        run_btn.click_input()
        log.info("Run button clicked (by name).")
        return

    # Last resort
    log.warning("Run button not found, trying Ctrl+R")
    safe_send_keys("^r", sa)


def wait_for_backtest_completion(strategy_name, start_time, timeout=None):
    """Wait for results JSON to appear. Polls at 0.5s intervals for fast detection."""
    if timeout is None:
        cfg = load_config()
        timeout = cfg.get("automation", {}).get("resultWaitTimeoutSeconds", 300)
    log.info(f"Waiting for results (timeout={timeout}s)...")
    deadline = time.time() + timeout
    last_log = time.time()

    while time.time() < deadline:
        elapsed = time.time() - start_time

        # Check for results JSON
        result = get_latest_result(strategy_name, start_time)
        if result:
            # Quick file stability check (ensure write is complete)
            time.sleep(0.3)
            size1 = os.path.getsize(result)
            time.sleep(0.2)
            size2 = os.path.getsize(result)
            if size1 == size2 and size1 > 10:
                log.info(f"Results: {os.path.basename(result)} ({size2} bytes)")
                return result

        # Check for error file
        error = get_error_file(strategy_name, start_time)
        if error:
            log.error(f"Error file: {error}")
            try:
                with open(error, "r") as f:
                    log.error(f.read())
            except Exception as e:
                log.error(f"Could not read error file: {e}")
            return None

        if time.time() - last_log > 30:
            log.info(f"  Waiting... ({int(elapsed)}s)")
            last_log = time.time()

        time.sleep(0.5)

    log.error(f"Timed out after {timeout}s")
    return None


# ============================================================
# Full Pipeline
# ============================================================

def run_full_backtest(strategy_path, config=None):
    """
    Complete autonomous backtest pipeline.
    Returns: path to results JSON, or None on failure.
    """
    if config is None:
        config = load_config()

    strategy_name = Path(strategy_path).stem
    start_time = time.time()

    log.info("=" * 60)
    log.info(f"AUTONOMOUS BACKTEST: {strategy_name}")
    log.info("=" * 60)

    # Deploy
    ensure_addon_deployed()
    deploy_strategy(strategy_path)

    # Connect
    app = connect_nt8()

    # Compile (pass config for adaptive timeout)
    ok, compile_errors = compile_scripts(app, config=config)
    if not ok:
        log.error("FAILED: Compilation error")
        return {"status": "compile_error", "errors": compile_errors}

    # Open SA and select strategy only (don't override user's instrument/dates/commission)
    sa = get_or_open_strategy_analyzer(app)
    skip_configure = config.get("automation", {}).get("skipConfigure", False)
    if skip_configure:
        log.info("Skipping SA configuration (skipConfigure=true). Selecting strategy only.")
        select_strategy(sa, strategy_name)
    else:
        configure_strategy_analyzer(sa, strategy_name, config)

    # Run
    click_run(sa)
    time.sleep(0.5)

    # Wait for results (use config timeout)
    result_timeout = config.get("automation", {}).get("resultWaitTimeoutSeconds", 300)
    result_path = wait_for_backtest_completion(strategy_name, start_time, timeout=result_timeout)

    if result_path:
        log.info(f"SUCCESS: {result_path} ({time.time()-start_time:.1f}s)")
    else:
        log.error("FAILED: No results")

    return result_path


# ============================================================
# Utilities
# ============================================================

def format_date(date_str):
    """YYYY-MM-DD -> MM/dd/yyyy"""
    try:
        dt = datetime.strptime(date_str, "%Y-%m-%d")
        return dt.strftime("%m/%d/%Y")
    except Exception as e:
        log.debug(f"Date format error: {e}")
        return date_str


def get_latest_result(strategy_name, since_time):
    if not os.path.exists(RESULTS_DIR):
        return None
    candidates = []
    for f in os.listdir(RESULTS_DIR):
        if f.startswith(strategy_name) and f.endswith(".json"):
            fpath = os.path.join(RESULTS_DIR, f)
            if os.path.getmtime(fpath) > since_time:
                candidates.append(fpath)
    return max(candidates, key=os.path.getmtime) if candidates else None


def get_error_file(strategy_name, since_time):
    if not os.path.exists(RESULTS_DIR):
        return None
    for f in os.listdir(RESULTS_DIR):
        if strategy_name in f and "ERROR" in f:
            fpath = os.path.join(RESULTS_DIR, f)
            if os.path.getmtime(fpath) > since_time:
                return fpath
    return None


# ============================================================
# Debug
# ============================================================

def inspect_nt8():
    app = connect_nt8()
    print("\n=== NT8 Windows ===")
    for w in app.windows():
        title = w.window_text() or "(untitled)"
        cls = w.element_info.class_name
        print(f"  [{cls}] \"{title}\"")


def inspect_strategy_analyzer():
    app = connect_nt8()
    sa = get_window_wrapper(app, "Strategy Analyzer")
    if not sa:
        print("Strategy Analyzer not open.")
        return
    print("\n=== Strategy Analyzer Key Controls ===")
    for d in sa.descendants():
        try:
            aid = d.element_info.automation_id or ""
            ctype = d.element_info.control_type or ""
            name = d.element_info.name or ""
            if aid and ctype in ("Button", "Edit", "ComboBox", "Custom", "MenuItem"):
                val = ""
                try:
                    val = d.window_text() or ""
                except Exception:
                    pass
                print(f"  [{ctype}] auto_id=\"{aid}\" name=\"{name}\" val=\"{val}\"")
        except Exception as e:
            log.debug(f"inspect_strategy_analyzer error: {e}")
