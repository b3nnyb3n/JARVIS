using System.Diagnostics;
using Jarvis.Records;


// Usage: Jarvis.Starter <data folder> [--restore <unpacked backup>] [extra arguments for the host]. Loads no add-ons.
if (args.Length < 1) return 2;
int code = 0;
var more = args.Skip(1).ToList();
string? restore = null;
if (more.IndexOf("--restore") is >= 0 and var at && at + 1 < more.Count) { restore = more[at + 1]; more.RemoveRange(at, 2); }
void Note(string text) { try { File.AppendAllText(Path.Combine(args[0], "starter.txt"), $"{DateTime.Now:s} {text}{Environment.NewLine}"); } catch (Exception e) when (e is IOException or UnauthorizedAccessException) { } }
try
{
    RecoveryResult result = null!;
    var clock = Stopwatch.StartNew();
    while (true) // the host that called us may still be closing, or another program may hold a file for a moment
        try { result = restore is null ? Recovery.Run(args[0]) : Recovery.Restore(args[0], restore); break; }
        catch (Exception e) when (clock.ElapsedMilliseconds < 5000 && (e is IOException or UnauthorizedAccessException || e is SqliteException { IsDamage: false })) { Thread.Sleep(100); }
    Note(result.ToString());
    if (restore is not null) more.AddRange(["--say", "The backup is in place. Jobs are paused until you press Resume." + (result.HistoryGap ? " Part of the history is missing: look at the screen." : "")]);
}
catch (Exception e) { Note($"FAILED {e}"); code = 1; if (restore is not null) more.AddRange(["--say", $"The backup was not put in place: {e.Message}"]); }

// Also after a failure: the host then shows Ben why it cannot start. It does not come back here.
var host = Path.Combine(AppContext.BaseDirectory, "Jarvis.Host.exe");
if (!File.Exists(host)) return 3;
var start = new ProcessStartInfo(host) { UseShellExecute = false };
foreach (var a in (string[])["--data", args[0], "--from-starter", .. more]) start.ArgumentList.Add(a);
Process.Start(start);
return code;
