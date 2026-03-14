"""
NT8 Auto-Reconnect Monitor

Monitors NinjaTrader 8 connection status and automatically reconnects
when a disconnect is detected. Reactivates strategies/scripts that were
running before the disconnect.

Uses pywinauto to drive NT8's GUI, consistent with the NT8Bridge patterns.

Usage:
    python nt8_reconnect.py                  # Run with defaults
    python nt8_reconnect.py --config reconnect_config.json
    python nt8_reconnect.py --poll-interval 10 --max-retries 5
    python nt8_reconnect.py --status         # Check connection status once and exit
"""

import os
import sys
import time
import json
import glob
import ctypes
import signal
import logging
import argparse
from datetime import datetime
from pathlib import Path

from pywinauto import Application, Desktop
from pywinauto.keyboard import send_keys

# ============================================================
# Constants
# ============================================================

BRIDGE_ROOT = r"C:\Users\Zeno\AI\NT8Bridge"
LOG_DIR = os.path.join(BRIDGE_ROOT, "Logs")
CONFIG_DIR = os.path.join(BRIDGE_ROOT, "Config")
DEFAULT_CONFIG_PATH = os.path.join(CONFIG_DIR, "reconnect_config.json")

# NT8 log directory (standard location)
NT8_LOG_DIR = os.path.join(
    os.path.expanduser("~"), "Documents", "NinjaTrader 8", "log"
)

# Known disconnect indicators in NT8 GUI
DISCONNECT_KEYWORDS = [
    "Disconnected",
    "Connection lost",
    "Unable to connect",
    "Not connected",
]

# Known connected indicators
CONNECTED_KEYWORDS = [
    "Connected",
]

# Default configuration
DEFAULT_CONFIG = {
    "poll_interval_seconds": 15,
    "max_retries": 10,
    "retry_delay_seconds": 30,
    "retry_backoff_multiplier": 1.5,
    "max_retry_delay_seconds": 300,
    "monitor_log_files": True,
    "log_tail_lines": 50,
    "connections_to_monitor": [],  # Empty = monitor all connections
    "reactivate_strategies": True,
    "notify_on_reconnect": False,
}

# ============================================================
# Logging
# ============================================================

os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s: %(message)s",
    handlers=[
        logging.FileHandler(
            os.path.join(LOG_DIR, f"reconnect_{datetime.now():%Y%m%d_%H%M%S}.log")
        ),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("NT8Reconnect")

# ============================================================
# Win32 helpers
# ============================================================

user32 = ctypes.windll.user32
SW_MINIMIZE = 6
SW_RESTORE = 9


# ============================================================
# Configuration
# ============================================================

def load_config(config_path=None):
    """Load reconnect configuration, falling back to defaults."""
    config = dict(DEFAULT_CONFIG)

    path = config_path or DEFAULT_CONFIG_PATH
    if os.path.exists(path):
        try:
            with open(path, "r") as f:
                user_config = json.load(f)
            config.update(user_config)
            log.info(f"Loaded config from {path}")
        except Exception as e:
            log.warning(f"Could not load config from {path}: {e}")
    else:
        log.info("Using default configuration")

    return config


def save_default_config():
    """Write default config file if it doesn't exist."""
    os.makedirs(CONFIG_DIR, exist_ok=True)
    if not os.path.exists(DEFAULT_CONFIG_PATH):
        with open(DEFAULT_CONFIG_PATH, "w") as f:
            json.dump(DEFAULT_CONFIG, f, indent=2)
        log.info(f"Created default config: {DEFAULT_CONFIG_PATH}")


# ============================================================
# NT8 Connection
# ============================================================

def find_nt8_pid():
    """Find NT8 process ID by looking for ControlCenter window class."""
    desktop = Desktop(backend="uia")
    for w in desktop.windows():
        try:
            if w.element_info.class_name == "ControlCenter":
                return w.element_info.process_id
        except Exception:
            pass
    # Fallback: look for any NT8 window by title
    for w in desktop.windows():
        try:
            title = w.window_text() or ""
            if "NinjaTrader" in title:
                return w.element_info.process_id
        except Exception:
            pass
    return None


def connect_nt8():
    """Connect to running NinjaTrader 8 via pywinauto."""
    pid = find_nt8_pid()
    if not pid:
        return None
    try:
        app = Application(backend="uia").connect(process=pid)
        return app
    except Exception as e:
        log.error(f"Failed to connect to NT8 process: {e}")
        return None


def get_control_center(app):
    """Get the ControlCenter window wrapper."""
    for w in app.windows():
        try:
            if w.element_info.class_name == "ControlCenter":
                return w
        except Exception:
            pass
    return None


def get_window(app, title_substr):
    """Get a window by title substring."""
    for w in app.windows():
        try:
            if title_substr in (w.window_text() or ""):
                return w
        except Exception:
            pass
    return None


def find_ctrl(parent, auto_id=None, control_type=None, name=None, first=True):
    """Search descendants for matching controls."""
    results = []
    try:
        for d in parent.descendants():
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
            except Exception:
                pass
    except Exception:
        pass
    return results if not first else None


# ============================================================
# Connection Status Detection
# ============================================================

def check_connection_status_gui(app):
    """
    Check NT8 connection status via GUI inspection.

    Returns a dict with:
        - connected: bool (True if at least one connection is active)
        - connections: list of dicts with name, status, connected fields
        - raw_texts: list of all status-related text found in GUI
    """
    result = {
        "connected": True,  # Assume connected until proven otherwise
        "connections": [],
        "raw_texts": [],
    }

    cc = get_control_center(app)
    if not cc:
        log.warning("ControlCenter window not found")
        result["connected"] = False
        return result

    # Scan ControlCenter descendants for connection status indicators
    try:
        for d in cc.descendants():
            try:
                text = d.window_text() or ""
                ctype = d.element_info.control_type or ""
                aid = d.element_info.automation_id or ""

                if not text:
                    continue

                # Look for connection-related controls
                # NT8 shows connection status in the status bar and connection tabs
                for keyword in DISCONNECT_KEYWORDS:
                    if keyword.lower() in text.lower():
                        result["raw_texts"].append(text)
                        result["connections"].append({
                            "name": text,
                            "status": "disconnected",
                            "connected": False,
                            "control_type": ctype,
                            "automation_id": aid,
                        })
                        result["connected"] = False

                for keyword in CONNECTED_KEYWORDS:
                    if keyword.lower() in text.lower():
                        result["raw_texts"].append(text)
                        result["connections"].append({
                            "name": text,
                            "status": "connected",
                            "connected": True,
                            "control_type": ctype,
                            "automation_id": aid,
                        })
            except Exception:
                pass
    except Exception as e:
        log.warning(f"Error scanning ControlCenter: {e}")

    return result


def check_nt8_logs_for_disconnect():
    """
    Check NT8's own log files for recent disconnect messages.

    Returns a list of disconnect-related log lines found recently.
    """
    disconnects = []

    if not os.path.exists(NT8_LOG_DIR):
        return disconnects

    # Find the most recent log file
    log_files = sorted(
        glob.glob(os.path.join(NT8_LOG_DIR, "*.log")),
        key=os.path.getmtime,
        reverse=True,
    )

    if not log_files:
        return disconnects

    latest_log = log_files[0]
    try:
        with open(latest_log, "r", encoding="utf-8", errors="ignore") as f:
            # Read last N lines
            lines = f.readlines()
            tail = lines[-50:] if len(lines) > 50 else lines

        for line in tail:
            line_lower = line.lower()
            if any(kw.lower() in line_lower for kw in DISCONNECT_KEYWORDS):
                disconnects.append(line.strip())
            if "connection" in line_lower and (
                "error" in line_lower or "failed" in line_lower or "lost" in line_lower
            ):
                disconnects.append(line.strip())
    except Exception as e:
        log.warning(f"Error reading NT8 log {latest_log}: {e}")

    return disconnects


def is_connected(app, config):
    """
    Combined connection check using GUI status and log files.

    Returns (connected: bool, details: dict)
    """
    gui_status = check_connection_status_gui(app)
    details = {"gui": gui_status, "log_disconnects": []}

    if config.get("monitor_log_files", True):
        log_disconnects = check_nt8_logs_for_disconnect()
        details["log_disconnects"] = log_disconnects

    # If GUI explicitly shows disconnect, trust it
    if not gui_status["connected"] and gui_status["connections"]:
        return False, details

    # If we found no disconnect indicators at all, assume connected
    return gui_status["connected"], details


# ============================================================
# Reconnection
# ============================================================

def trigger_reconnect(app):
    """
    Trigger NT8 reconnection via the Connections menu.

    NT8 Control Center -> Connections menu -> Connect
    """
    log.info("Triggering reconnection...")

    cc = get_control_center(app)
    if not cc:
        log.error("Cannot reconnect: ControlCenter not found")
        return False

    try:
        # Focus the Control Center
        try:
            hwnd = cc.handle
            user32.ShowWindow(hwnd, SW_RESTORE)
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.5)
        except Exception:
            cc.set_focus()
            time.sleep(0.5)

        # Method 1: Try the Connections menu via menu bar
        # NT8 Control Center has a "Connections" menu
        menu_bar = find_ctrl(cc, control_type="MenuBar")
        if menu_bar:
            conn_menu = find_ctrl(menu_bar, name="Connections", control_type="MenuItem")
            if conn_menu:
                conn_menu.click_input()
                time.sleep(1)

                # Look for "Connect" or reconnect option in the dropdown
                desktop = Desktop(backend="uia")
                for w in desktop.windows():
                    try:
                        for d in w.descendants():
                            try:
                                text = d.window_text() or ""
                                ctype = d.element_info.control_type or ""
                                if ctype == "MenuItem" and "connect" in text.lower():
                                    if "disconnect" not in text.lower():
                                        d.click_input()
                                        log.info(f"Clicked reconnect menu item: '{text}'")
                                        time.sleep(2)
                                        return True
                            except Exception:
                                pass
                    except Exception:
                        pass

                # Close menu if we didn't find Connect
                send_keys("{ESCAPE}")
                time.sleep(0.3)

        # Method 2: Try keyboard shortcut approach
        # Open Connections menu with Alt+C (common NT8 shortcut)
        log.info("Trying Connections menu via keyboard...")
        send_keys("%c")  # Alt+C for Connections
        time.sleep(1)

        desktop = Desktop(backend="uia")
        for w in desktop.windows():
            try:
                for d in w.descendants():
                    try:
                        text = d.window_text() or ""
                        ctype = d.element_info.control_type or ""
                        if ctype == "MenuItem" and "connect" in text.lower():
                            if "disconnect" not in text.lower():
                                d.click_input()
                                log.info(f"Clicked: '{text}'")
                                time.sleep(2)
                                return True
                    except Exception:
                        pass
            except Exception:
                pass

        send_keys("{ESCAPE}")
        time.sleep(0.3)

        # Method 3: Right-click on connection status in the Connections tab
        log.info("Trying right-click on connection in Connections tab...")
        conn_tab = find_ctrl(cc, name="Connections", control_type="TabItem")
        if conn_tab:
            conn_tab.click_input()
            time.sleep(0.5)

            # Find disconnected connection items and right-click -> Connect
            for d in cc.descendants():
                try:
                    text = d.window_text() or ""
                    if any(kw.lower() in text.lower() for kw in DISCONNECT_KEYWORDS):
                        d.click_input(button="right")
                        time.sleep(0.5)

                        # Find "Connect" in context menu
                        for w2 in Desktop(backend="uia").windows():
                            try:
                                for item in w2.descendants():
                                    try:
                                        item_text = item.window_text() or ""
                                        if (
                                            item.element_info.control_type == "MenuItem"
                                            and "connect" in item_text.lower()
                                            and "disconnect" not in item_text.lower()
                                        ):
                                            item.click_input()
                                            log.info(f"Right-click connect: '{item_text}'")
                                            time.sleep(2)
                                            return True
                                    except Exception:
                                        pass
                            except Exception:
                                pass

                        send_keys("{ESCAPE}")
                except Exception:
                    pass

        # Method 4: Last resort - close and reopen the connection
        # This navigates: File -> Properties -> Data Connections
        log.info("Attempting connection reset via properties...")
        send_keys("%f")  # Alt+F (File)
        time.sleep(0.5)
        send_keys("{ESCAPE}")

        log.warning("Could not find a Connect action in the menu")
        return False

    except Exception as e:
        log.error(f"Reconnection failed: {e}")
        return False


def verify_reconnection(app, timeout=30):
    """Wait and verify that reconnection succeeded."""
    log.info(f"Verifying reconnection (timeout={timeout}s)...")
    deadline = time.time() + timeout

    while time.time() < deadline:
        gui_status = check_connection_status_gui(app)
        if gui_status["connected"]:
            # Double-check: no disconnected connections
            disconnected = [
                c for c in gui_status["connections"] if not c["connected"]
            ]
            if not disconnected:
                log.info("Reconnection verified - all connections active")
                return True

        time.sleep(3)

    log.warning("Reconnection verification timed out")
    return False


# ============================================================
# Strategy Reactivation
# ============================================================

class StrategyTracker:
    """Tracks which strategies were active before disconnect."""

    def __init__(self):
        self.active_strategies = []
        self.state_file = os.path.join(CONFIG_DIR, "active_strategies.json")
        self._load_state()

    def _load_state(self):
        """Load saved strategy state from disk."""
        if os.path.exists(self.state_file):
            try:
                with open(self.state_file, "r") as f:
                    self.active_strategies = json.load(f)
            except Exception:
                self.active_strategies = []

    def _save_state(self):
        """Persist strategy state to disk."""
        os.makedirs(os.path.dirname(self.state_file), exist_ok=True)
        with open(self.state_file, "w") as f:
            json.dump(self.active_strategies, f, indent=2)

    def scan_active_strategies(self, app):
        """
        Scan NT8 for currently active/enabled strategies.
        Looks in the Strategies tab of the Control Center.
        """
        strategies = []
        cc = get_control_center(app)
        if not cc:
            return strategies

        try:
            # Look for the Strategies tab in Control Center
            strat_tab = find_ctrl(cc, name="Strategies", control_type="TabItem")
            if strat_tab:
                strat_tab.click_input()
                time.sleep(0.5)

            # Scan for DataGrid rows or list items representing strategies
            for d in cc.descendants():
                try:
                    ctype = d.element_info.control_type or ""
                    text = d.window_text() or ""
                    aid = d.element_info.automation_id or ""

                    # Strategy entries are usually DataItem or ListItem
                    if ctype in ("DataItem", "ListItem", "Custom") and text:
                        # Check if the strategy row indicates "Enabled" or "Running"
                        row_text = text.lower()
                        if "enabled" in row_text or "running" in row_text:
                            strategies.append({
                                "name": text,
                                "automation_id": aid,
                                "timestamp": datetime.now().isoformat(),
                            })
                except Exception:
                    pass

        except Exception as e:
            log.warning(f"Error scanning strategies: {e}")

        if strategies:
            self.active_strategies = strategies
            self._save_state()
            log.info(f"Tracked {len(strategies)} active strategies")

        return strategies

    def reactivate_strategies(self, app):
        """
        Reactivate previously tracked strategies after reconnection.
        Uses the Strategies tab in Control Center.
        """
        if not self.active_strategies:
            log.info("No strategies to reactivate")
            return True

        log.info(f"Reactivating {len(self.active_strategies)} strategies...")

        cc = get_control_center(app)
        if not cc:
            log.error("Cannot reactivate: ControlCenter not found")
            return False

        try:
            # Focus the Strategies tab
            strat_tab = find_ctrl(cc, name="Strategies", control_type="TabItem")
            if strat_tab:
                strat_tab.click_input()
                time.sleep(0.5)

            reactivated = 0
            for strat in self.active_strategies:
                strat_name = strat.get("name", "")
                log.info(f"  Reactivating: {strat_name}")

                # Find the strategy row and try to enable it
                for d in cc.descendants():
                    try:
                        text = d.window_text() or ""
                        if strat_name and strat_name in text:
                            # Right-click to get context menu
                            d.click_input(button="right")
                            time.sleep(0.5)

                            # Look for "Enable" or "Start" in context menu
                            desktop = Desktop(backend="uia")
                            for w in desktop.windows():
                                try:
                                    for item in w.descendants():
                                        try:
                                            item_text = item.window_text() or ""
                                            item_type = item.element_info.control_type
                                            if item_type == "MenuItem" and item_text.lower() in (
                                                "enable",
                                                "start",
                                                "activate",
                                            ):
                                                item.click_input()
                                                reactivated += 1
                                                log.info(f"    Reactivated via '{item_text}'")
                                                time.sleep(1)
                                                break
                                        except Exception:
                                            pass
                                except Exception:
                                    pass

                            send_keys("{ESCAPE}")
                            time.sleep(0.3)
                            break
                    except Exception:
                        pass

            log.info(f"Reactivated {reactivated}/{len(self.active_strategies)} strategies")
            return reactivated > 0 or len(self.active_strategies) == 0

        except Exception as e:
            log.error(f"Strategy reactivation failed: {e}")
            return False


# ============================================================
# Reconnection Event Log
# ============================================================

class ReconnectEventLog:
    """Persistent log of all reconnection events."""

    def __init__(self):
        self.log_file = os.path.join(LOG_DIR, "reconnect_events.json")
        self.events = self._load()

    def _load(self):
        if os.path.exists(self.log_file):
            try:
                with open(self.log_file, "r") as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def _save(self):
        with open(self.log_file, "w") as f:
            json.dump(self.events, f, indent=2)

    def add_event(self, event_type, details=None):
        event = {
            "timestamp": datetime.now().isoformat(),
            "type": event_type,
            "details": details or {},
        }
        self.events.append(event)
        self._save()
        return event

    def get_recent(self, count=20):
        return self.events[-count:]


# ============================================================
# Main Monitor Loop
# ============================================================

class NT8ReconnectMonitor:
    """Main monitor that polls for disconnects and auto-reconnects."""

    def __init__(self, config):
        self.config = config
        self.running = False
        self.consecutive_failures = 0
        self.current_retry_delay = config["retry_delay_seconds"]
        self.strategy_tracker = StrategyTracker()
        self.event_log = ReconnectEventLog()
        self.total_reconnects = 0
        self.app = None

    def start(self):
        """Start the monitoring loop."""
        self.running = True
        log.info("=" * 60)
        log.info("NT8 Auto-Reconnect Monitor Starting")
        log.info("=" * 60)
        log.info(f"  Poll interval: {self.config['poll_interval_seconds']}s")
        log.info(f"  Max retries: {self.config['max_retries']}")
        log.info(f"  Retry delay: {self.config['retry_delay_seconds']}s")
        log.info(f"  Backoff multiplier: {self.config['retry_backoff_multiplier']}")
        log.info(f"  Monitor logs: {self.config['monitor_log_files']}")
        log.info(f"  Reactivate strategies: {self.config['reactivate_strategies']}")
        log.info("=" * 60)

        # Initial connection
        self.app = connect_nt8()
        if not self.app:
            log.error("NinjaTrader 8 is not running. Waiting for it to start...")
            self._wait_for_nt8()

        if not self.app:
            log.error("Could not connect to NinjaTrader 8. Exiting.")
            return

        log.info("Connected to NinjaTrader 8")
        self.event_log.add_event("monitor_started")

        # Track initial active strategies
        if self.config["reactivate_strategies"]:
            self.strategy_tracker.scan_active_strategies(self.app)

        # Main monitoring loop
        try:
            self._monitor_loop()
        except KeyboardInterrupt:
            log.info("\nMonitor stopped by user (Ctrl+C)")
        finally:
            self.running = False
            self.event_log.add_event(
                "monitor_stopped",
                {"total_reconnects": self.total_reconnects},
            )
            log.info(f"Total reconnections: {self.total_reconnects}")

    def _wait_for_nt8(self):
        """Wait for NT8 to start, checking every 10 seconds."""
        for _ in range(60):  # Wait up to 10 minutes
            time.sleep(10)
            self.app = connect_nt8()
            if self.app:
                return
            if not self.running:
                return

    def _monitor_loop(self):
        """Main polling loop."""
        while self.running:
            try:
                # Verify NT8 is still running
                try:
                    pid = find_nt8_pid()
                    if not pid:
                        log.warning("NT8 process not found - may have crashed")
                        self.event_log.add_event("nt8_not_found")
                        self._wait_for_nt8()
                        if not self.app:
                            log.error("NT8 did not restart. Exiting monitor.")
                            return
                        log.info("NT8 restarted, resuming monitoring")
                        self.event_log.add_event("nt8_restarted")
                        continue
                except Exception:
                    pass

                # Refresh pywinauto connection (handles may go stale)
                try:
                    self.app = connect_nt8()
                except Exception as e:
                    log.warning(f"Refreshing NT8 connection: {e}")
                    time.sleep(5)
                    continue

                if not self.app:
                    log.warning("Lost pywinauto connection to NT8")
                    time.sleep(10)
                    continue

                # Check connection status
                connected, details = is_connected(self.app, self.config)

                if connected:
                    # All good - reset retry state
                    if self.consecutive_failures > 0:
                        log.info("Connection restored after previous failures")
                        self.consecutive_failures = 0
                        self.current_retry_delay = self.config["retry_delay_seconds"]

                    # Periodically re-scan active strategies
                    if self.config["reactivate_strategies"]:
                        self.strategy_tracker.scan_active_strategies(self.app)

                else:
                    # Disconnect detected
                    log.warning("DISCONNECT DETECTED")
                    log.warning(f"  GUI status: {details['gui']['raw_texts']}")
                    if details.get("log_disconnects"):
                        for line in details["log_disconnects"][-3:]:
                            log.warning(f"  NT8 log: {line}")

                    self.event_log.add_event("disconnect_detected", {
                        "gui_texts": details["gui"]["raw_texts"],
                        "log_lines": details.get("log_disconnects", [])[-5:],
                    })

                    # Attempt reconnection
                    self._handle_disconnect()

            except Exception as e:
                log.error(f"Monitor loop error: {e}")
                time.sleep(10)

            # Wait before next poll
            time.sleep(self.config["poll_interval_seconds"])

    def _handle_disconnect(self):
        """Handle a detected disconnect with retry logic."""
        max_retries = self.config["max_retries"]

        while self.consecutive_failures < max_retries and self.running:
            self.consecutive_failures += 1
            attempt = self.consecutive_failures

            log.info(f"Reconnect attempt {attempt}/{max_retries}")
            log.info(f"  Retry delay: {self.current_retry_delay:.0f}s")

            self.event_log.add_event("reconnect_attempt", {"attempt": attempt})

            # Wait before retry (with backoff)
            if attempt > 1:
                log.info(f"  Waiting {self.current_retry_delay:.0f}s before retry...")
                time.sleep(self.current_retry_delay)

                # Apply backoff
                self.current_retry_delay = min(
                    self.current_retry_delay * self.config["retry_backoff_multiplier"],
                    self.config["max_retry_delay_seconds"],
                )

            # Refresh connection to NT8
            self.app = connect_nt8()
            if not self.app:
                log.error("  Cannot connect to NT8 process")
                continue

            # Trigger reconnection
            success = trigger_reconnect(self.app)
            if not success:
                log.warning(f"  Reconnect trigger failed (attempt {attempt})")
                continue

            # Verify
            if verify_reconnection(self.app, timeout=30):
                self.total_reconnects += 1
                log.info(f"RECONNECTED (attempt {attempt}, total: {self.total_reconnects})")

                self.event_log.add_event("reconnect_success", {
                    "attempt": attempt,
                    "total_reconnects": self.total_reconnects,
                })

                # Reactivate strategies
                if self.config["reactivate_strategies"]:
                    log.info("Reactivating strategies...")
                    time.sleep(5)  # Give NT8 a moment to stabilize
                    self.strategy_tracker.reactivate_strategies(self.app)
                    self.event_log.add_event("strategies_reactivated")

                # Reset retry state
                self.consecutive_failures = 0
                self.current_retry_delay = self.config["retry_delay_seconds"]
                return
            else:
                log.warning(f"  Reconnect not verified (attempt {attempt})")

        if self.consecutive_failures >= max_retries:
            log.error(f"FAILED: Max retries ({max_retries}) exhausted")
            self.event_log.add_event("reconnect_failed_max_retries", {
                "max_retries": max_retries,
            })
            # Reset for next disconnect cycle
            self.consecutive_failures = 0
            self.current_retry_delay = self.config["retry_delay_seconds"]


# ============================================================
# Status Check (one-shot)
# ============================================================

def check_status():
    """One-shot status check - print and exit."""
    app = connect_nt8()
    if not app:
        print("NinjaTrader 8 is not running or not found.")
        sys.exit(1)

    print("Connected to NinjaTrader 8")
    print()

    gui_status = check_connection_status_gui(app)
    print(f"Connection status: {'CONNECTED' if gui_status['connected'] else 'DISCONNECTED'}")

    if gui_status["connections"]:
        print(f"Connections found: {len(gui_status['connections'])}")
        for conn in gui_status["connections"]:
            status_str = "OK" if conn["connected"] else "DOWN"
            print(f"  [{status_str}] {conn['name']}")
    else:
        print("No explicit connection indicators found in GUI")
        print("(This may be normal if NT8 doesn't show connection status prominently)")

    if gui_status["raw_texts"]:
        print(f"\nRaw status texts:")
        for t in gui_status["raw_texts"]:
            print(f"  {t}")

    log_disconnects = check_nt8_logs_for_disconnect()
    if log_disconnects:
        print(f"\nRecent disconnect entries in NT8 logs:")
        for line in log_disconnects[-5:]:
            print(f"  {line}")
    else:
        print("\nNo recent disconnect entries in NT8 logs")

    # Show reconnect event history
    event_log = ReconnectEventLog()
    recent = event_log.get_recent(10)
    if recent:
        print(f"\nRecent reconnect events ({len(recent)}):")
        for evt in recent:
            print(f"  [{evt['timestamp']}] {evt['type']}")


# ============================================================
# CLI
# ============================================================

def parse_args():
    parser = argparse.ArgumentParser(
        description="NT8 Auto-Reconnect Monitor",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python nt8_reconnect.py                    Run with defaults
  python nt8_reconnect.py --status           Check status once and exit
  python nt8_reconnect.py --poll-interval 10 Poll every 10 seconds
  python nt8_reconnect.py --max-retries 5    Max 5 reconnect attempts
  python nt8_reconnect.py --config my.json   Use custom config file
        """,
    )
    parser.add_argument(
        "--config", type=str, default=None, help="Path to config JSON file"
    )
    parser.add_argument(
        "--poll-interval",
        type=int,
        default=None,
        help="Seconds between connection checks (default: 15)",
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=None,
        help="Max reconnection attempts before giving up (default: 10)",
    )
    parser.add_argument(
        "--retry-delay",
        type=int,
        default=None,
        help="Initial delay between retries in seconds (default: 30)",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="Check connection status once and exit",
    )
    parser.add_argument(
        "--no-strategy-reactivation",
        action="store_true",
        help="Disable automatic strategy reactivation after reconnect",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    if args.status:
        check_status()
        sys.exit(0)

    # Load config
    config = load_config(args.config)

    # Override config with CLI args
    if args.poll_interval is not None:
        config["poll_interval_seconds"] = args.poll_interval
    if args.max_retries is not None:
        config["max_retries"] = args.max_retries
    if args.retry_delay is not None:
        config["retry_delay_seconds"] = args.retry_delay
    if args.no_strategy_reactivation:
        config["reactivate_strategies"] = False

    # Save default config for reference
    save_default_config()

    # Start monitor
    monitor = NT8ReconnectMonitor(config)

    # Handle graceful shutdown
    def signal_handler(signum, frame):
        log.info("Shutdown signal received")
        monitor.running = False

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    monitor.start()


if __name__ == "__main__":
    main()
