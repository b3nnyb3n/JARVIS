using System.Diagnostics;
using Jarvis.Tests;

if (args is ["--sleep"]) { Thread.Sleep(120_000); return 0; }
if (args is ["--fake-screen", var fakeMode, var fakeFile]) { Stage3.PretendScreen(fakeMode, fakeFile); return 0; }
if (args is ["--crash-child", var crashDir, var where]) { Tests.CrashChild(crashDir, where); return 0; }

string Arg(string name, string other) => Array.IndexOf(args, name) is >= 0 and var i && i + 1 < args.Length ? args[i + 1] : other;
var runs = Path.GetFullPath(Arg("--runs", "runs"));
var only = Arg("--only", "");
var work = Path.Combine(runs, "work", DateTime.Now.ToString("yyyyMMdd-HHmmss-") + Environment.ProcessId);
Directory.CreateDirectory(work);
using var log = new StreamWriter(Path.Combine(runs, only == "" ? "test-log.txt" : $"test-log-partial-{Environment.ProcessId}.txt")) { AutoFlush = true };
void Say(string s) { Console.WriteLine(s); log.WriteLine(s); }

Say($"JARVIS heart tests, {DateTime.Now:yyyy-MM-dd HH:mm:ss}, {Environment.OSVersion}, .NET {Environment.Version}");
Say($"Data for this run: {work}");
int pass = 0, fail = 0;
var chosen = Tests.All.Concat(Fixes.All).Concat(Stage3.All).Select((t, i) => (t.Name, t.Run, N: i + 1)).Where(t => t.Name != "" && only.Split('|').Any(o => t.Name.Contains(o, StringComparison.OrdinalIgnoreCase))).ToList();
// Each test has its own folder and Core, so several go side by side.
var results = new System.Collections.Concurrent.ConcurrentDictionary<int, string>();
Parallel.ForEach(chosen, new ParallelOptions { MaxDegreeOfParallelism = Math.Clamp(Environment.ProcessorCount / 3, 2, 6) }, One);
foreach (var r in results.OrderBy(r => r.Key)) Say(r.Value);

void One((string Name, Func<string, string> Run, int N) t)
{
    var clock = Stopwatch.StartNew();
    try { var seen = t.Run(Path.Combine(work, $"{t.N:00}")); Interlocked.Increment(ref pass); results[t.N] = $"PASS  {t.N:00} {t.Name} [{clock.ElapsedMilliseconds} ms]\n        saw: {seen}"; }
    catch (Exception e) { Interlocked.Increment(ref fail); results[t.N] = $"FAIL  {t.N:00} {t.Name} [{clock.ElapsedMilliseconds} ms]\n        {(e is CheckFailed ? e.Message : e.ToString())}"; }
}
Say($"{pass} PASS, {fail} FAIL");
return fail == 0 && pass > 0 ? 0 : 1;
