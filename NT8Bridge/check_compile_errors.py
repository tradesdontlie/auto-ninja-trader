"""Compile NinjaScript and read the Output panel for errors."""
import sys
import time
import subprocess

sys.path.insert(0, r"C:\Users\Zeno\AI\NT8Bridge")

from nt8_auto import connect_nt8, get_window_wrapper, focus, find_ctrl
from pywinauto import Desktop
from pywinauto.keyboard import send_keys

app = connect_nt8()

# Find NinjaScript Editor
editor = get_window_wrapper(app, "NinjaScript Editor")
if not editor:
    print("NinjaScript Editor not open!")
    sys.exit(1)

focus(editor)
time.sleep(0.5)

# Press F5 to compile
print("Compiling (F5)...")
send_keys("{F5}")
time.sleep(15)  # Wait for compilation

# Re-get editor reference after compile
editor = get_window_wrapper(app, "NinjaScript Editor")
if not editor:
    print("NinjaScript Editor lost after compile!")
    sys.exit(1)

# Now inspect the editor window for output/error panels
print("\n=== All controls in NinjaScript Editor ===")
for d in editor.descendants():
    try:
        ctype = d.element_info.control_type or ""
        aid = d.element_info.automation_id or ""
        cls = d.element_info.class_name or ""
        name = d.window_text() or ""

        # Look for output panels, text boxes, or anything with error content
        if ctype in ("Edit", "Document", "Text", "Pane", "DataGrid", "List", "Table"):
            if name and len(name) > 5:
                # Truncate long text
                display = name[:200] if len(name) > 200 else name
                print(f"  [{ctype}] aid='{aid}' class='{cls}' text='{display}'")
        elif "error" in (aid + cls + name).lower() or "output" in (aid + cls + name).lower():
            display = name[:200] if len(name) > 200 else name
            print(f"  [{ctype}] aid='{aid}' class='{cls}' text='{display}'")
    except:
        pass

# Also look for the NinjaScript Output window
print("\n=== Looking for NinjaScript Output window ===")
output_win = get_window_wrapper(app, "NinjaScript Output")
if output_win:
    print("Found NinjaScript Output window!")
    for d in output_win.descendants():
        try:
            ctype = d.element_info.control_type or ""
            name = d.window_text() or ""
            aid = d.element_info.automation_id or ""
            if name and len(name) > 2:
                display = name[:500] if len(name) > 500 else name
                print(f"  [{ctype}] aid='{aid}' text='{display}'")
        except:
            pass
else:
    print("NinjaScript Output window not found.")

# Try finding output tab in the editor itself
print("\n=== Searching for output/error content in editor tabs ===")
for d in editor.descendants():
    try:
        ctype = d.element_info.control_type or ""
        aid = d.element_info.automation_id or ""
        name = d.window_text() or ""
        # Look for tab items that might be Output/Errors
        if ctype == "TabItem":
            print(f"  TabItem: aid='{aid}' text='{name}'")
        # Look for RichEdit or TextBox controls
        if ctype in ("Edit", "Document") and cls in ("RichTextBox", "TextBox", "RichEdit20W"):
            txt = name[:500] if len(name) > 500 else name
            print(f"  [{ctype}] class='{cls}' text='{txt}'")
    except:
        pass

# Search for DataGrid (errors list) - specifically the gridErrors
print("\n=== Error Grid (gridErrors) ===")
grid = find_ctrl(editor, auto_id="gridErrors")
if grid:
    print("Found gridErrors control")

    # Try clipboard approach: click on grid, Ctrl+A, Ctrl+C
    print("  Trying clipboard extraction...")
    try:
        grid.click_input()
        time.sleep(0.5)
        send_keys("^a")  # Select all
        time.sleep(0.3)
        send_keys("^c")  # Copy
        time.sleep(0.5)

        # Read clipboard via ctypes
        import ctypes
        CF_UNICODETEXT = 13
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32

        user32.OpenClipboard(0)
        try:
            if user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
                data = user32.GetClipboardData(CF_UNICODETEXT)
                if data:
                    kernel32.GlobalLock.restype = ctypes.c_void_p
                    text_ptr = kernel32.GlobalLock(data)
                    if text_ptr:
                        clip_text = ctypes.wstring_at(text_ptr)
                        kernel32.GlobalUnlock(data)
                        print(f"  Clipboard content:\n{clip_text[:3000]}")
                    else:
                        print("  GlobalLock returned null")
                else:
                    print("  No clipboard data")
            else:
                print("  No unicode text on clipboard")
        finally:
            user32.CloseClipboard()
    except Exception as e:
        print(f"  Clipboard approach failed: {e}")

    # Enumerate ALL descendants of the error grid
    all_texts = []
    for child in grid.descendants():
        try:
            ct = child.element_info.control_type or ""
            txt = child.window_text() or ""
            aid2 = child.element_info.automation_id or ""
            cls2 = child.element_info.class_name or ""
            # Print everything that has text content
            if txt and len(txt.strip()) > 0:
                print(f"    [{ct}] aid='{aid2}' cls='{cls2}' text='{txt[:300]}'")
                all_texts.append((ct, aid2, txt))
        except:
            pass

    # Try to parse error rows from collected texts
    # Headers are: NinjaScript File, Error, Code, Line, Column
    # Each error row should have 5 cells
    print("\n=== Parsed Errors ===")
    error_cells = [t[2] for t in all_texts if t[0] == "Text"
                   and t[2] not in ("NinjaScript File", "Error", "Code", "Line", "Column",
                                     "Records")]
    if error_cells:
        # Group into rows of 5 (file, error, code, line, column)
        i = 0
        error_count = 0
        while i + 4 < len(error_cells):
            file_name = error_cells[i]
            error_msg = error_cells[i+1]
            code = error_cells[i+2]
            line = error_cells[i+3]
            col = error_cells[i+4]
            error_count += 1
            print(f"  ERROR {error_count}: File={file_name} Line={line} Col={col} Code={code}")
            print(f"         Message: {error_msg}")
            i += 5
        if error_count == 0:
            # Try individual items
            for txt in error_cells:
                print(f"  Cell: '{txt}'")
    else:
        print("  No error cells found in grid.")
else:
    print("gridErrors control not found - compilation may have succeeded!")

# Also try DataItem approach
print("\n=== DataItem rows ===")
for d in editor.descendants():
    try:
        ctype = d.element_info.control_type or ""
        if ctype == "DataItem":
            txt = d.window_text() or ""
            print(f"  DataItem: '{txt[:300]}'")
            # Get cells within the row
            for cell in d.children():
                try:
                    cell_txt = cell.window_text() or ""
                    cell_type = cell.element_info.control_type or ""
                    if cell_txt:
                        print(f"    Cell [{cell_type}]: '{cell_txt[:200]}'")
                except:
                    pass
    except:
        pass

# Final summary
print("\n=== COMPILATION SUMMARY ===")
# Check if error message is visible
has_errors = False
for d in editor.descendants():
    try:
        txt = d.window_text() or ""
        if "following programming errors must be resolved" in txt:
            has_errors = True
            break
        if "following warnings have been detected" in txt.lower():
            print("WARNINGS detected (non-blocking)")
    except:
        pass

if has_errors:
    print("STATUS: ERRORS FOUND - compilation failed")
else:
    print("STATUS: NO ERRORS - compilation successful")
