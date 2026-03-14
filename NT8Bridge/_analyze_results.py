import json, os, glob

results_dir = r"C:\Users\Zeno\AI\NT8Bridge\Results"
files = glob.glob(os.path.join(results_dir, "*.json"))

entries = []
for f in files:
    try:
        with open(f) as fh:
            data = json.load(fh)
        perf = data.get("Performance", {})
        pf = perf.get("ProfitFactor", 0)
        trades = perf.get("TotalTrades", 0)
        net = perf.get("NetProfit", 0)
        wr = perf.get("WinRate", 0)
        dd = perf.get("MaxDrawdown", 0)
        sharpe = perf.get("SharpeRatio", 0)
        sortino = perf.get("SortinoRatio", 0)
        bp = data.get("BarsPeriod", "?")
        params = data.get("Parameters", {})
        entries.append({
            "file": os.path.basename(f),
            "pf": pf, "trades": trades, "net": net,
            "wr": wr, "dd": dd, "bp": bp, "params": params,
            "sharpe": sharpe, "sortino": sortino
        })
    except:
        pass

# Sort by PF * min(trades/500, 1) to balance PF with sufficient trades
entries.sort(key=lambda x: x["pf"] * min(x["trades"]/500.0, 1.0) if x["trades"] > 0 else 0, reverse=True)

print("TOP 10 RESULTS (ranked by PF balanced with trade count, 500+ preferred):")
print("=" * 110)
print(f"{'#':<3} {'File':<45} {'PF':>6} {'Trades':>7} {'WR%':>5} {'Net$':>10} {'DD$':>10} {'Sharpe':>6} {'BP'}")
print("-" * 110)
for i, e in enumerate(entries[:10], 1):
    print(f"{i:<3} {e['file']:<45} {e['pf']:>6.3f} {e['trades']:>7} {e['wr']:>5.1f} {e['net']:>10,.0f} {e['dd']:>10,.0f} {e['sharpe']:>6.2f} {e['bp']}")

print("\n\nPARAMETERS FOR TOP 5:")
print("=" * 80)
for i, e in enumerate(entries[:5], 1):
    print(f"\n#{i} {e['file']}")
    print(f"   PF={e['pf']:.3f} | Trades={e['trades']} | Net=${e['net']:,.0f} | DD=${e['dd']:,.0f} | Sharpe={e['sharpe']:.2f}")
    if e["params"]:
        for k, v in e["params"].items():
            print(f"   {k}: {v}")
    else:
        print("   (No Parameters section saved)")
