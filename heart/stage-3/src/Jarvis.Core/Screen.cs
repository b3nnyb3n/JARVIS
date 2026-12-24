using System.Collections.Concurrent;
using System.Diagnostics;
using System.IO.Pipes;
using System.Runtime.InteropServices;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Jarvis.Contracts;
using Jarvis.Records;

namespace Jarvis.Core;

/// <summary>
/// Opens the screen and is the only way in for it. The screen shows and asks; everything is decided here.
/// Who may speak as Ben: only the process Core launched itself, over a pipe open to Ben's Windows user only, with a secret
/// that was given to that process alone and works once. LIMIT: Windows does not stop a program that already runs as Ben from
/// taking over another of Ben's programs.
/// </summary>
public sealed partial class Screen
{
    readonly JarvisCore _core;
    readonly object _m = new();
    Link? _link;
    int _refusedLogged;
    internal Screen(JarvisCore core) { _core = core; Commands = MakeCommands(); }

    [DllImport("kernel32", SetLastError = true)] static extern bool GetNamedPipeClientProcessId(nint pipe, out uint process);
    [DllImport("user32")] static extern bool AllowSetForegroundWindow(int process);

    /// <summary>True while the screen that proved itself is connected.</summary>
    public bool IsOpen { get { lock (_m) return _link is { Me: not null, Over: false }; } }
    /// <summary>For the fake screen test: where a stranger would have to knock.</summary>
    internal string? PipeName { get { lock (_m) return _link?.Name; } }
    internal string? SecretForTest { get { lock (_m) return _link?.Secret is { } s ? Convert.ToHexString(s) : null; } }
    internal int Refused;

    /// <summary>Opens the window, or brings the open one to the front.</summary>
    public string Open(Connection ben)
    {
        _core.Door.RequireBen(ben);
        lock (_m)
        {
            if (_link is { Over: false } open && !open.Process.HasExited) { AllowSetForegroundWindow(open.Process.Id); open.Say(new JsonObject { ["type"] = "show" }); return "The screen is open."; }
            if (_core.Options.ScreenPath is not { } program || !File.Exists(program)) throw new InvalidOperationException("the screen program is not there");
            _link?.End();
            _link = new Link(this, program);
            return "The screen opens.";
        }
    }

    internal void Close() { lock (_m) { _link?.Say(new JsonObject { ["type"] = "bye" }); _link?.End(); _link = null; } }

    void Stranger(string why)
    {
        int n = Interlocked.Increment(ref Refused);
        if (n == 1) _core.Notice("A program tried to pass as the JARVIS screen and was refused.");
        if (Interlocked.Increment(ref _refusedLogged) <= 5) _core.Recorder.Add(tx => tx.Log("screen-refused", ("why", why))); // no more, so it cannot fill the disk
    }

    /// <summary>One launched screen, from its start to its end.</summary>
    sealed class Link
    {
        readonly Screen _all; readonly JarvisCore _core;
        readonly NamedPipeServerStream _pipe;
        readonly BlockingCollection<string> _out = new(2000);
        readonly Thread _writer;
        readonly BlockingCollection<Action> _line = [], _slow = [];
        readonly AutoResetEvent _look = new(false);
        public readonly string Name = $"jarvis-screen-{Convert.ToHexString(RandomNumberGenerator.GetBytes(16))}";
        public byte[]? Secret = RandomNumberGenerator.GetBytes(32);
        public Process Process { get; }
        public Connection? Me; public volatile bool Over;
        volatile string _last = "";

        public Link(Screen all, string program)
        {
            (_all, _core) = (all, all._core);
            // Made before the screen starts and refused if the name exists, so nobody can stand in for Core either.
            _pipe = new(Name, PipeDirection.InOut, 1, PipeTransmissionMode.Byte, PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly | PipeOptions.FirstPipeInstance);
            _writer = new(Write) { IsBackground = true, Name = "to screen" };
            try
            {
                Process = Process.Start(new ProcessStartInfo(program, _core.Options.ScreenArguments) { UseShellExecute = false, RedirectStandardInput = true })!;
                AllowSetForegroundWindow(Process.Id);
                // Over its private input, not its command line, which every program can read.
                Process.StandardInput.WriteLine(JsonSerializer.Serialize(new ScreenLaunch(Name, Convert.ToHexString(Secret), Path.Combine(_core.Paths.Dir, "screen-profile"))));
                Process.StandardInput.Close();
            }
            catch (IOException) when (Process is not null) { } // it ended at once; Listen notices
            catch { _pipe.Dispose(); throw; }
            Start("screen", Listen);
        }

        static void Start(string name, Action run) => new Thread(() => run()) { IsBackground = true, Name = name }.Start();

        void Listen()
        {
            try
            {
                using var never = new CancellationTokenSource(TimeSpan.FromSeconds(60));
                _ = Process.WaitForExitAsync().ContinueWith(_ => { try { never.Cancel(); } catch (ObjectDisposedException) { } });
                while (true)
                {
                    _pipe.WaitForConnectionAsync(never.Token).GetAwaiter().GetResult();
                    if (Proof() is not { } why) break;
                    _all.Stranger(why);
                    _pipe.Disconnect();
                }
                Me = _core.Door.OpenScreen();
                _writer.Start();
                Say(new JsonObject { ["type"] = "welcome" });
                Start("screen requests", () => { foreach (var w in _line.GetConsumingEnumerable()) w(); });
                Start("screen slow requests", () => { foreach (var w in _slow.GetConsumingEnumerable()) w(); });
                Start("screen state", Show);
                using var lines = new StreamReader(_pipe, new UTF8Encoding(false), false, 4096, leaveOpen: true);
                while (lines.ReadLine() is { } line) Take(line);
            }
            catch (Exception e) when (e is IOException or OperationCanceledException or ObjectDisposedException or InvalidOperationException) { }
            finally { End(); }
        }

        /// <summary>Null when it is the screen Core launched. The process is looked at before a single byte is read.</summary>
        string? Proof()
        {
            if (!GetNamedPipeClientProcessId(_pipe.SafePipeHandle.DangerousGetHandle(), out uint process) || process != Process.Id || Process.HasExited) return "not the program that was launched";
            var hello = new byte[64]; int have = 0;
            using var wait = new CancellationTokenSource(TimeSpan.FromSeconds(10));
            try { while (have < 64) { int n = _pipe.ReadAsync(hello.AsMemory(have), wait.Token).AsTask().GetAwaiter().GetResult(); if (n == 0) return "it said nothing"; have += n; } }
            catch (OperationCanceledException) { return "it said nothing"; }
            if (Secret is not { } secret) return "the secret was already used";
            if (!CryptographicOperations.FixedTimeEquals(hello, Encoding.ASCII.GetBytes(Convert.ToHexString(secret)))) return "wrong secret";
            CryptographicOperations.ZeroMemory(secret); Secret = null;
            return null;
        }

        public void Say(JsonObject m)
        {
            try { if (!Over && !_out.TryAdd(m.ToJsonString())) End(); } // it has stopped reading
            catch (InvalidOperationException) { }
        }

        void Write()
        {
            try { foreach (var line in _out.GetConsumingEnumerable()) _pipe.Write(Encoding.UTF8.GetBytes(line + "\n")); }
            catch (Exception e) when (e is IOException or ObjectDisposedException or InvalidOperationException) { }
        }

        void Take(string line)
        {
            JsonObject? m;
            try { m = line.Length > 200_000 ? null : JsonNode.Parse(line) as JsonObject; } catch (JsonException) { return; }
            if (m is null || (string?)m["op"] is not { } op) return;
            var id = m["id"]?.DeepClone();
            if (op == "state") { _last = ""; _look.Set(); return; }
            var args = m["args"] as JsonObject ?? [];
            if (_all.Find(op, args, out var why) is not { } found) { Answer(id, false, why, null); return; }
            void Do()
            {
                try { var (text, data) = found.Command.Run(Me!, found.Args); Answer(id, true, text, data); }
                catch (PassphraseNeededException e) { Answer(id, false, e.Message, new JsonObject { ["needPassphrase"] = true }); }
                catch (Exception e) { Answer(id, false, $"That did not work: {e.Message}", null); }
                _look.Set();
                // What it did may have changed what Health should say, and the next regular check can be half a minute away.
                if (found.Command.Lane == Lane.Slow && !Over) { try { _core.CheckHealth(); } catch (Exception e) when (e is SqliteException or IOException or ObjectDisposedException or InvalidOperationException) { } _look.Set(); }
            }
            switch (found.Command.Lane)
            {
                case Lane.Stop: new Thread(Do) { IsBackground = true, Name = "stop", Priority = ThreadPriority.Highest }.Start(); break; // waits for nothing
                case Lane.Slow: _slow.Add(Do); break;
                default: _line.Add(Do); break;
            }
        }

        void Answer(JsonNode? id, bool ok, string text, JsonNode? data) => Say(new JsonObject { ["type"] = "answer", ["id"] = id, ["ok"] = ok, ["text"] = text, ["data"] = data });

        void Show()
        {
            while (!Over)
            {
                try
                {
                    var now = _all.State(Me!);
                    var text = now.ToJsonString();
                    if (text != _last) { _last = text; Say(new JsonObject { ["type"] = "state", ["state"] = now }); }
                }
                catch (Exception e) when (e is SqliteException or IOException) { } // busy; shown at the next look
                catch (Exception e) when (e is NotBenException or ObjectDisposedException or InvalidOperationException) { if (Over) return; }
                _look.WaitOne(1000);
            }
        }

        /// <summary>The window is gone or must go. Nothing that JARVIS does is touched.</summary>
        public void End()
        {
            lock (_line) { if (Over) return; Over = true; }
            if (Me is { } me) me.Closed = true;
            _line.CompleteAdding(); _slow.CompleteAdding(); _look.Set(); _out.CompleteAdding();
            // The last words get a moment to go out; a window that does not read them does not hold up anything for longer.
            if (_writer.IsAlive && Thread.CurrentThread != _writer) _writer.Join(1000);
            _pipe.Dispose();
            // A program that never proved to be the screen has no window of Ben's to keep. Core started it, so Core ends it.
            if (Me is null) try { Process.Kill(); } catch (Exception e) when (e is InvalidOperationException or System.ComponentModel.Win32Exception) { }
        }
    }
}
