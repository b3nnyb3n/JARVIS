using System.IO.Pipes;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Jarvis.Contracts;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace Jarvis.Screen;

/// <summary>Shows Core's state and passes presses on. It decides nothing and keeps nothing. Closing it stops nothing.</summary>
static class Program
{
    [STAThread]
    static int Main(string[] args)
    {
        // These could otherwise open the page to other programs.
        foreach (var name in Environment.GetEnvironmentVariables().Keys.Cast<string>().Where(n => n.StartsWith("WEBVIEW2_", StringComparison.OrdinalIgnoreCase)).ToList()) Environment.SetEnvironmentVariable(name, null);
        bool test = args.Contains("--off-screen");
        int Tell(string text, int code) { if (!test) MessageBox.Show(text, "JARVIS"); return code; }

        ScreenLaunch? launch = null;
        // Only Core gives this line, on the private input of the screen it launched.
        if (Console.IsInputRedirected)
            try { launch = JsonSerializer.Deserialize<ScreenLaunch>(Console.In.ReadLine() ?? "null"); } catch (JsonException) { }
        if (launch is null) return Tell("Open the screen from the JARVIS icon near the clock.", 2);

        var pipe = new NamedPipeClientStream(".", launch.Pipe, PipeDirection.InOut, PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly);
        try
        {
            pipe.Connect(20_000);
            pipe.Write(Encoding.ASCII.GetBytes(launch.Secret));
        }
        catch (Exception e) when (e is IOException or TimeoutException or UnauthorizedAccessException) { return Tell("The screen could not reach JARVIS.", 3); }

        ApplicationConfiguration.Initialize();
        int port = Array.IndexOf(args, "--test-port") is >= 0 and var i && i + 1 < args.Length ? int.Parse(args[i + 1]) : 0;
        Application.Run(new Window(pipe, launch.Profile, test, port));
        return 0;
    }
}

sealed class Window : Form
{
    const string Home = "https://jarvis.screen/";
    readonly NamedPipeClientStream _pipe; readonly string _profile; readonly bool _test; readonly int _port;
    readonly WebView2 _web = new() { Dock = DockStyle.Fill };
    readonly Queue<string> _early = new();
    bool _ready;

    public Window(NamedPipeClientStream pipe, string profile, bool test, int port)
    {
        (_pipe, _profile, _test, _port) = (pipe, profile, test, port);
        Text = "JARVIS"; Icon = SystemIcons.Shield; BackColor = Color.FromArgb(20, 24, 30);
        MinimumSize = new Size(720, 520); ClientSize = new Size(1280, 860); StartPosition = FormStartPosition.CenterScreen;
        if (test) { ShowInTaskbar = false; StartPosition = FormStartPosition.Manual; Location = new Point(-20000, -20000); }
        Controls.Add(_web);
        Load += async (_, _) =>
        {
            try { await Begin(); }
            catch (Exception e) when (e is WebView2RuntimeNotFoundException or System.Runtime.InteropServices.COMException or InvalidOperationException)
            { if (!_test) MessageBox.Show($"The screen could not start. JARVIS itself goes on; use the icon near the clock.\n\n{e.Message}", "JARVIS"); Close(); }
        };
    }
    protected override bool ShowWithoutActivation => _test;

    async Task Begin()
    {
        var options = new CoreWebView2EnvironmentOptions
        {
            // Nothing of the page goes out: no crash reports with what was typed, no background traffic.
            IsCustomCrashReportingEnabled = true,
            AdditionalBrowserArguments = "--disable-background-networking --disable-component-update" + (_port > 0 ? $" --remote-debugging-port={_port} --disable-features=CalculateNativeWinOcclusion" : ""),
        };
        var environment = await CoreWebView2Environment.CreateAsync(null, _profile, options);
        var controller = environment.CreateCoreWebView2ControllerOptions();
        controller.IsInPrivateModeEnabled = true; // nothing typed is kept on the disk
        await _web.EnsureCoreWebView2Async(environment, controller);
        var core = _web.CoreWebView2; var s = core.Settings;
        s.AreDevToolsEnabled = false; s.AreDefaultContextMenusEnabled = false; s.IsStatusBarEnabled = false; s.AreHostObjectsAllowed = false;
        s.IsPasswordAutosaveEnabled = false; s.IsGeneralAutofillEnabled = false; s.IsReputationCheckingRequired = false; s.AreBrowserAcceleratorKeysEnabled = false;

        // Only the pages built into this program. Everything else is answered with nothing and never leaves the PC.
        core.AddWebResourceRequestedFilter("*", CoreWebView2WebResourceContext.All, CoreWebView2WebResourceRequestSourceKinds.All);
        core.WebResourceRequested += (_, e) => e.Response = Page(environment, e.Request.Uri);
        core.NavigationStarting += (_, e) => e.Cancel = !e.Uri.StartsWith(Home, StringComparison.Ordinal);
        core.FrameNavigationStarting += (_, e) => e.Cancel = true;
        core.NewWindowRequested += (_, e) => e.Handled = true;
        core.DownloadStarting += (_, e) => e.Cancel = true;
        core.PermissionRequested += (_, e) => e.State = CoreWebView2PermissionState.Deny;
        core.ProcessFailed += (_, e) => { if (e.ProcessFailedKind is CoreWebView2ProcessFailedKind.RenderProcessExited or CoreWebView2ProcessFailedKind.RenderProcessUnresponsive) { _ready = false; core.Reload(); } else Close(); };
        core.WebMessageReceived += (_, e) => { if (e.Source.StartsWith(Home, StringComparison.Ordinal)) FromPage(e.WebMessageAsJson); };
        core.Navigate(Home + "index.html");
        new Thread(FromCore) { IsBackground = true, Name = "from Core" }.Start();
    }

    static readonly Dictionary<string, string> Kinds = new() { ["index.html"] = "text/html; charset=utf-8", ["app.css"] = "text/css; charset=utf-8", ["app.js"] = "text/javascript; charset=utf-8" };
    static CoreWebView2WebResourceResponse Page(CoreWebView2Environment environment, string uri)
    {
        var name = uri.StartsWith(Home, StringComparison.Ordinal) ? uri[Home.Length..] : "";
        if (!Kinds.TryGetValue(name, out var kind)) return environment.CreateWebResourceResponse(null, 403, "Not here", "");
        return environment.CreateWebResourceResponse(typeof(Window).Assembly.GetManifestResourceStream(name), 200, "OK",
            $"Content-Type: {kind}\r\nCache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\nContent-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'");
    }

    void FromPage(string json)
    {
        if (JsonNode.Parse(json) is not JsonObject m) return;
        if ((string?)m["op"] == "state") { _ready = true; while (_early.TryDequeue(out var line)) _web.CoreWebView2.PostWebMessageAsJson(line); }
        try { _pipe.Write(Encoding.UTF8.GetBytes(m.ToJsonString() + "\n")); } catch (Exception e) when (e is IOException or ObjectDisposedException or InvalidOperationException) { Gone(); }
    }

    void FromCore()
    {
        try
        {
            using var lines = new StreamReader(_pipe, new UTF8Encoding(false));
            while (lines.ReadLine() is { } line)
                BeginInvoke(() =>
                {
                    switch ((string?)JsonNode.Parse(line)?["type"])
                    {
                        case "bye": Close(); break;
                        case "show": if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal; if (!_test) Activate(); break;
                        default: if (_ready) _web.CoreWebView2.PostWebMessageAsJson(line); else _early.Enqueue(line); break;
                    }
                });
        }
        catch (Exception e) when (e is IOException or ObjectDisposedException or InvalidOperationException) { }
        try { BeginInvoke(Gone); } catch (InvalidOperationException) { }
    }

    /// <summary>JARVIS ended without a word. The window stays, says so, and can do nothing.</summary>
    void Gone() { if (_ready && !IsDisposed) _web.CoreWebView2.PostWebMessageAsJson("{\"type\":\"gone\"}"); }

    protected override void OnFormClosed(FormClosedEventArgs e) { _pipe.Dispose(); _web.Dispose(); base.OnFormClosed(e); }
}
