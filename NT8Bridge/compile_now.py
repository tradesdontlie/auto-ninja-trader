"""Quick compile script for NinjaTrader 8"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from nt8_auto import connect_nt8, compile_scripts, ensure_addon_deployed


if __name__ == "__main__":
    try:
        # Optionally deploy a strategy file first
        if len(sys.argv) > 1:
            from nt8_auto import deploy_strategy
            ensure_addon_deployed()
            deploy_strategy(os.path.abspath(sys.argv[1]))

        print("Connecting to NinjaTrader 8...")
        app = connect_nt8()

        print("Compiling scripts...")
        ok, errors = compile_scripts(app)

        if ok:
            print("\n=== COMPILATION SUCCESSFUL ===")
        else:
            print(f"\n=== COMPILATION FAILED: {len(errors)} error(s) ===")
            for i, err in enumerate(errors, 1):
                print(f"  [{i}] {err.get('file', '?')}:{err.get('line', '?')}:{err.get('column', '?')} "
                      f"[{err.get('code', '')}] {err.get('error', '')}")
            sys.exit(1)
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
