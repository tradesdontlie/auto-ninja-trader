#region Using declarations
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Threading;
using NinjaTrader.Cbi;
using NinjaTrader.Data;
using NinjaTrader.NinjaScript;
using NinjaTrader.NinjaScript.Strategies;
#endregion

namespace NinjaTrader.NinjaScript.AddOns
{
    /// <summary>
    /// BacktestBridge AddOn - Watches for new strategy files and copies them
    /// to the NT8 Strategies folder. Strategies self-report results via
    /// BacktestBridgeReporter.WriteResults() in State.Terminated.
    /// </summary>
    public class BacktestBridge : AddOnBase
    {
        private FileSystemWatcher fileWatcher;
        private Thread workerThread;
        private volatile bool isRunning;
        private ConcurrentQueue<string> pendingFiles;
        private string logFilePath;
        private readonly object logLock = new object();
        private readonly ConcurrentDictionary<string, DateTime> recentEvents = new ConcurrentDictionary<string, DateTime>();
        private static readonly TimeSpan DedupeWindow = TimeSpan.FromSeconds(2);

        private static readonly string BridgeRoot = @"C:\Users\babco\zenom-strategies\NT8Bridge";
        private static readonly string WatchFolder = Path.Combine(BridgeRoot, "Strategies");
        private static readonly string LogsFolder = Path.Combine(BridgeRoot, "Logs");
        private static readonly string CompileSignalPath = Path.Combine(LogsFolder, "compile_status.signal");

        protected override void OnStateChange()
        {
            if (State == State.SetDefaults)
            {
                Description = "BacktestBridge - watches for strategy files and deploys them to NT8";
                Name = "BacktestBridge";
            }
            else if (State == State.Active)
            {
                WriteCompileSignal("compiled", true, null);
                Initialize();
            }
            else if (State == State.Terminated)
            {
                WriteCompileSignal("compiling", false, null);
                Shutdown();
            }
        }

        private void Initialize()
        {
            try
            {
                Directory.CreateDirectory(WatchFolder);
                Directory.CreateDirectory(LogsFolder);
                Directory.CreateDirectory(Path.Combine(BridgeRoot, "Results"));
                Directory.CreateDirectory(Path.Combine(BridgeRoot, "Config"));

                logFilePath = Path.Combine(LogsFolder, $"bridge_{DateTime.Now:yyyyMMdd_HHmmss}.log");
                pendingFiles = new ConcurrentQueue<string>();

                Log("BacktestBridge initializing...");
                Log($"Watch folder: {WatchFolder}");
                Log($"NT8 Strategies: {GetNT8StrategiesPath()}");

                StartFileWatcher();
                // Worker thread and auto-scan disabled — nt8_auto.py handles deployment and compilation

                Log("BacktestBridge initialized successfully.");
            }
            catch (Exception ex)
            {
                LogError($"Initialization failed: {ex.Message}");
            }
        }

        private string GetNT8StrategiesPath()
        {
            return Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments),
                "NinjaTrader 8", "bin", "Custom", "Strategies");
        }

        #region File Watcher
        private void StartFileWatcher()
        {
            fileWatcher = new FileSystemWatcher
            {
                Path = WatchFolder,
                Filter = "*.cs",
                NotifyFilter = NotifyFilters.FileName | NotifyFilters.LastWrite,
                EnableRaisingEvents = true
            };

            fileWatcher.Created += OnFileEvent;
            fileWatcher.Changed += OnFileEvent;
        }

        private void OnFileEvent(object sender, FileSystemEventArgs e)
        {
            var now = DateTime.UtcNow;
            string key = e.FullPath.ToLowerInvariant();

            // Deduplicate: ignore if same file was enqueued within the last 2 seconds
            if (recentEvents.TryGetValue(key, out DateTime lastTime)
                && (now - lastTime) < DedupeWindow)
            {
                return;
            }
            recentEvents[key] = now;

            // Log only — deployment and compilation are handled by nt8_auto.py
            Log($"File detected: {e.Name} ({e.ChangeType})");
        }

        private void ScanExistingFiles()
        {
            string processedDir = Path.Combine(WatchFolder, ".deployed");
            Directory.CreateDirectory(processedDir);

            foreach (string file in Directory.GetFiles(WatchFolder, "*.cs"))
            {
                string marker = Path.Combine(processedDir, Path.GetFileName(file) + ".deployed");
                if (!File.Exists(marker))
                {
                    Log($"Found undeployed strategy: {Path.GetFileName(file)}");
                    pendingFiles.Enqueue(file);
                }
            }
        }
        #endregion

        #region Worker Thread
        private void StartWorkerThread()
        {
            isRunning = true;
            workerThread = new Thread(() =>
            {
                while (isRunning)
                {
                    try
                    {
                        if (pendingFiles.TryDequeue(out string filePath))
                        {
                            DeployStrategy(filePath);
                        }
                        else
                        {
                            Thread.Sleep(2000);
                        }
                    }
                    catch (Exception ex)
                    {
                        LogError($"Worker error: {ex.Message}");
                        Thread.Sleep(5000);
                    }
                }
            })
            {
                IsBackground = true,
                Name = "BacktestBridge_Deployer"
            };
            workerThread.Start();
        }
        #endregion

        #region Strategy Deployment
        private void DeployStrategy(string sourcePath)
        {
            string fileName = Path.GetFileName(sourcePath);
            string strategyName = Path.GetFileNameWithoutExtension(sourcePath);

            try
            {
                // Validate it looks like a NinjaScript strategy
                string content = File.ReadAllText(sourcePath);
                if (!content.Contains("namespace NinjaTrader.NinjaScript.Strategies"))
                {
                    LogError($"File {fileName} does not appear to be a NinjaScript strategy (missing namespace)");
                    return;
                }
                if (!content.Contains(": Strategy"))
                {
                    LogError($"File {fileName} does not inherit from Strategy");
                    return;
                }

                // Copy to NT8 Strategies folder
                string destPath = Path.Combine(GetNT8StrategiesPath(), fileName);
                File.Copy(sourcePath, destPath, overwrite: true);
                Log($"Deployed: {fileName} -> {destPath}");

                // Mark as deployed
                string processedDir = Path.Combine(WatchFolder, ".deployed");
                Directory.CreateDirectory(processedDir);
                File.WriteAllText(
                    Path.Combine(processedDir, fileName + ".deployed"),
                    $"{DateTime.Now:o}|{destPath}");

                Log($"Strategy '{strategyName}' deployed. Open NinjaScript Editor and press F5 to compile, then run in Strategy Analyzer.");
            }
            catch (Exception ex)
            {
                LogError($"Failed to deploy {fileName}: {ex.Message}");
            }
        }
        #endregion

        #region Logging
        private void Log(string message)
        {
            string entry = $"[{DateTime.Now:yyyy-MM-dd HH:mm:ss.fff}] [INFO] {message}";
            WriteLog(entry);
            NinjaTrader.Code.Output.Process(entry, PrintTo.OutputTab1);
        }

        private void LogError(string message)
        {
            string entry = $"[{DateTime.Now:yyyy-MM-dd HH:mm:ss.fff}] [ERROR] {message}";
            WriteLog(entry);
            NinjaTrader.Code.Output.Process(entry, PrintTo.OutputTab2);
        }

        private void WriteLog(string entry)
        {
            lock (logLock)
            {
                try { File.AppendAllText(logFilePath, entry + Environment.NewLine); }
                catch { }
            }
        }
        #endregion

        #region Compile Signal
        private void WriteCompileSignal(string status, bool success, string error)
        {
            try
            {
                Directory.CreateDirectory(LogsFolder);

                var signal = new Dictionary<string, object>
                {
                    ["status"] = status,
                    ["timestamp"] = DateTime.Now.ToString("yyyy-MM-ddTHH:mm:ss"),
                    ["success"] = success
                };
                if (error != null)
                    signal["error"] = error;

                string json = BacktestBridgeReporter.SerializeSignalJson(signal);

                // Atomic write: write to temp file, then rename
                string tempPath = CompileSignalPath + ".tmp";
                File.WriteAllText(tempPath, json);
                if (File.Exists(CompileSignalPath))
                    File.Delete(CompileSignalPath);
                File.Move(tempPath, CompileSignalPath);
            }
            catch { }
        }
        #endregion

        #region Shutdown
        private void Shutdown()
        {
            isRunning = false;
            if (fileWatcher != null)
            {
                fileWatcher.EnableRaisingEvents = false;
                fileWatcher.Dispose();
            }
            if (workerThread != null && workerThread.IsAlive)
                workerThread.Join(3000);
            Log("BacktestBridge shutdown.");
        }
        #endregion
    }

    /// <summary>
    /// Static reporter that strategies call from State.Terminated to write
    /// their backtest results to JSON. Uses only documented NT8 APIs.
    ///
    /// Usage in any strategy:
    ///   else if (State == State.Terminated)
    ///   {
    ///       AddOns.BacktestBridgeReporter.WriteResults(this);
    ///   }
    /// </summary>
    public static class BacktestBridgeReporter
    {
        private static readonly string ResultsFolder = @"C:\Users\babco\zenom-strategies\NT8Bridge\Results";

        public static void WriteResults(Strategy strategy)
        {
            try
            {
                if (strategy.SystemPerformance == null)
                    return;

                var perf = strategy.SystemPerformance;
                var allTrades = perf.AllTrades;

                if (allTrades == null || allTrades.Count == 0)
                    return;

                Directory.CreateDirectory(ResultsFolder);

                var result = BuildResult(strategy, perf);
                string json = SerializeToJson(result);

                string fileName = $"{strategy.Name}_{DateTime.Now:yyyyMMdd_HHmmss}.json";
                string filePath = Path.Combine(ResultsFolder, fileName);
                File.WriteAllText(filePath, json);
            }
            catch (Exception ex)
            {
                try
                {
                    string errPath = Path.Combine(ResultsFolder,
                        $"{strategy.Name}_ERROR_{DateTime.Now:yyyyMMdd_HHmmss}.txt");
                    File.WriteAllText(errPath, $"Error writing results: {ex.Message}\n{ex.StackTrace}");
                }
                catch { }
            }
        }

        private static Dictionary<string, object> BuildResult(Strategy strategy, SystemPerformance perf)
        {
            var allTrades = perf.AllTrades;
            var winTrades = allTrades.WinningTrades;
            var loseTrades = allTrades.LosingTrades;
            var currency = allTrades.TradesPerformance.Currency;
            var pct = allTrades.TradesPerformance.Percent;

            // Derive GrossProfit/GrossLoss from sub-collections
            double grossProfit = winTrades.Count > 0
                ? winTrades.TradesPerformance.Currency.CumProfit : 0;
            double grossLoss = loseTrades.Count > 0
                ? loseTrades.TradesPerformance.Currency.CumProfit : 0;

            // Derive metrics from individual trades
            double totalCommission = 0;
            double largestWin = 0;
            double largestLoss = 0;
            int maxConsecWins = 0, maxConsecLosses = 0;
            int curConsecWins = 0, curConsecLosses = 0;
            foreach (Trade t in allTrades)
            {
                totalCommission += t.Commission;
                if (t.ProfitCurrency > largestWin) largestWin = t.ProfitCurrency;
                if (t.ProfitCurrency < largestLoss) largestLoss = t.ProfitCurrency;
                if (t.ProfitCurrency >= 0)
                {
                    curConsecWins++;
                    curConsecLosses = 0;
                    if (curConsecWins > maxConsecWins) maxConsecWins = curConsecWins;
                }
                else
                {
                    curConsecLosses++;
                    curConsecWins = 0;
                    if (curConsecLosses > maxConsecLosses) maxConsecLosses = curConsecLosses;
                }
            }

            // Core metrics
            var performance = new Dictionary<string, object>
            {
                ["NetProfit"] = Math.Round(currency.CumProfit, 2),
                ["GrossProfit"] = Math.Round(grossProfit, 2),
                ["GrossLoss"] = Math.Round(grossLoss, 2),
                ["ProfitFactor"] = grossLoss != 0
                    ? Math.Round(Math.Abs(grossProfit / grossLoss), 4) : 0,
                ["TotalTrades"] = allTrades.Count,
                ["WinningTrades"] = winTrades.Count,
                ["LosingTrades"] = loseTrades.Count,
                ["WinRate"] = allTrades.Count > 0
                    ? Math.Round((double)winTrades.Count / allTrades.Count * 100, 2) : 0,
                ["AvgTrade"] = allTrades.Count > 0
                    ? Math.Round(currency.CumProfit / allTrades.Count, 2) : 0,
                ["AvgWinningTrade"] = winTrades.Count > 0
                    ? Math.Round(winTrades.TradesPerformance.Currency.CumProfit / winTrades.Count, 2) : 0,
                ["AvgLosingTrade"] = loseTrades.Count > 0
                    ? Math.Round(loseTrades.TradesPerformance.Currency.CumProfit / loseTrades.Count, 2) : 0,
                ["LargestWin"] = Math.Round(largestWin, 2),
                ["LargestLoss"] = Math.Round(largestLoss, 2),
                ["MaxConsecutiveWins"] = maxConsecWins,
                ["MaxConsecutiveLosses"] = maxConsecLosses,
                ["MaxDrawdown"] = Math.Round(currency.Drawdown, 2),
                ["MaxDrawdownPercent"] = Math.Round(pct.Drawdown, 4),
                ["Commission"] = Math.Round(totalCommission, 2),
                ["Slippage"] = Math.Round(strategy.Slippage, 2),
            };

            // Calculate Sharpe and Sortino from trade returns
            var returns = new List<double>();
            foreach (Trade t in allTrades)
                returns.Add(t.ProfitCurrency);

            performance["SharpeRatio"] = Math.Round(CalcSharpe(returns), 4);
            performance["SortinoRatio"] = Math.Round(CalcSortino(returns), 4);

            // Build trade list
            var trades = new List<Dictionary<string, object>>();
            double cumPnL = 0;
            int num = 0;
            foreach (Trade t in allTrades)
            {
                num++;
                cumPnL += t.ProfitCurrency;
                trades.Add(new Dictionary<string, object>
                {
                    ["TradeNum"] = num,
                    ["Direction"] = t.Entry.MarketPosition == MarketPosition.Long ? "Long" : "Short",
                    ["EntryTime"] = t.Entry.Time.ToString("yyyy-MM-dd HH:mm:ss"),
                    ["EntryPrice"] = t.Entry.Price,
                    ["ExitTime"] = t.Exit.Time.ToString("yyyy-MM-dd HH:mm:ss"),
                    ["ExitPrice"] = t.Exit.Price,
                    ["Quantity"] = t.Entry.Quantity,
                    ["PnL"] = Math.Round(t.ProfitCurrency, 2),
                    ["CumulativePnL"] = Math.Round(cumPnL, 2),
                    ["EntryName"] = t.Entry.Name ?? "",
                    ["ExitName"] = t.Exit.Name ?? "",
                    ["MAE"] = Math.Round(t.MaeCurrency, 2),
                    ["MFE"] = Math.Round(t.MfeCurrency, 2)
                });
            }

            // Build equity curve
            var equity = new List<Dictionary<string, object>>();
            double bal = 0;
            double peak = 0;
            foreach (Trade t in allTrades)
            {
                bal += t.ProfitCurrency;
                peak = Math.Max(peak, bal);
                equity.Add(new Dictionary<string, object>
                {
                    ["Time"] = t.Exit.Time.ToString("yyyy-MM-dd HH:mm:ss"),
                    ["Equity"] = Math.Round(bal, 2),
                    ["Drawdown"] = Math.Round(peak - bal, 2)
                });
            }

            // Build daily PnL
            var dailyPnL = new List<Dictionary<string, object>>();
            var dailyGroups = new Dictionary<string, List<double>>();
            foreach (Trade t in allTrades)
            {
                string day = t.Exit.Time.ToString("yyyy-MM-dd");
                if (!dailyGroups.ContainsKey(day))
                    dailyGroups[day] = new List<double>();
                dailyGroups[day].Add(t.ProfitCurrency);
            }

            double cumDaily = 0;
            foreach (var kvp in dailyGroups.OrderBy(k => k.Key))
            {
                double dayPnL = kvp.Value.Sum();
                cumDaily += dayPnL;
                dailyPnL.Add(new Dictionary<string, object>
                {
                    ["Date"] = kvp.Key,
                    ["PnL"] = Math.Round(dayPnL, 2),
                    ["CumulativePnL"] = Math.Round(cumDaily, 2),
                    ["TradeCount"] = kvp.Value.Count
                });
            }

            // Assemble final result
            var result = new Dictionary<string, object>
            {
                ["StrategyName"] = strategy.Name,
                ["Instrument"] = strategy.Instrument?.FullName ?? "Unknown",
                ["BarsPeriod"] = strategy.BarsPeriods?[0]?.ToString() ?? "Unknown",
                ["BacktestRunTime"] = DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss"),
                ["Status"] = "Completed",
                ["Performance"] = performance,
                ["Trades"] = trades,
                ["EquityCurve"] = equity,
                ["DailyPnL"] = dailyPnL
            };

            return result;
        }

        private static double CalcSharpe(List<double> returns)
        {
            if (returns.Count < 2) return 0;
            double avg = returns.Average();
            double std = Math.Sqrt(returns.Sum(r => Math.Pow(r - avg, 2)) / (returns.Count - 1));
            if (std == 0) return 0;
            // Annualize assuming avg trades per day ~2, 252 days
            return (avg / std) * Math.Sqrt(Math.Min(returns.Count, 252));
        }

        private static double CalcSortino(List<double> returns)
        {
            if (returns.Count < 2) return 0;
            double avg = returns.Average();
            var neg = returns.Where(r => r < 0).ToList();
            if (!neg.Any()) return avg > 0 ? 99.99 : 0;
            double downDev = Math.Sqrt(neg.Sum(r => r * r) / neg.Count);
            if (downDev == 0) return 0;
            return (avg / downDev) * Math.Sqrt(Math.Min(returns.Count, 252));
        }

        /// <summary>
        /// Public entry point for serializing simple signal dictionaries.
        /// Used by BacktestBridge to write compile status signals.
        /// </summary>
        public static string SerializeSignalJson(Dictionary<string, object> data)
        {
            return SerializeToJson(data, 0);
        }

        #region Minimal JSON Serializer (no external dependencies)
        private static string SerializeToJson(object obj, int indent = 0)
        {
            if (obj == null) return "null";

            if (obj is string s)
                return $"\"{EscapeJson(s)}\"";

            if (obj is bool b)
                return b ? "true" : "false";

            if (obj is int || obj is long || obj is float || obj is double || obj is decimal)
                return Convert.ToString(obj, System.Globalization.CultureInfo.InvariantCulture);

            if (obj is DateTime dt)
                return $"\"{dt:yyyy-MM-dd HH:mm:ss}\"";

            if (obj is Dictionary<string, object> dict)
            {
                var sb = new System.Text.StringBuilder();
                sb.AppendLine("{");
                var entries = dict.ToList();
                for (int i = 0; i < entries.Count; i++)
                {
                    sb.Append(new string(' ', (indent + 1) * 2));
                    sb.Append($"\"{entries[i].Key}\": ");
                    sb.Append(SerializeToJson(entries[i].Value, indent + 1));
                    if (i < entries.Count - 1) sb.Append(",");
                    sb.AppendLine();
                }
                sb.Append(new string(' ', indent * 2));
                sb.Append("}");
                return sb.ToString();
            }

            if (obj is System.Collections.IList list)
            {
                if (list.Count == 0) return "[]";
                var sb = new System.Text.StringBuilder();
                sb.AppendLine("[");
                for (int i = 0; i < list.Count; i++)
                {
                    sb.Append(new string(' ', (indent + 1) * 2));
                    sb.Append(SerializeToJson(list[i], indent + 1));
                    if (i < list.Count - 1) sb.Append(",");
                    sb.AppendLine();
                }
                sb.Append(new string(' ', indent * 2));
                sb.Append("]");
                return sb.ToString();
            }

            return $"\"{EscapeJson(obj.ToString())}\"";
        }

        private static string EscapeJson(string s)
        {
            return s.Replace("\\", "\\\\")
                    .Replace("\"", "\\\"")
                    .Replace("\n", "\\n")
                    .Replace("\r", "\\r")
                    .Replace("\t", "\\t");
        }
        #endregion
    }
}
