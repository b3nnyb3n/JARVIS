using System.Net;
using System.Net.Http;
using System.Net.Sockets;
using System.Net.WebSockets;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Jarvis.Core;

namespace Jarvis.Tests;

/// <summary>Presses buttons in the real screen window, which is kept off the desktop. It reaches the page the way a developer's browser tools do.</summary>
sealed class ScreenPage : IDisposable
{
    readonly ClientWebSocket _to = new(); int _id;
    public static int FreePort() { var l = new TcpListener(IPAddress.Loopback, 0); l.Start(); int p = ((IPEndPoint)l.LocalEndpoint).Port; l.Stop(); return p; }
    public static string Program => Path.Combine(AppContext.BaseDirectory, "Jarvis.Screen.exe");
    public static Func<CoreOptions, CoreOptions> On(int port) => o => o with { ScreenPath = Program, ScreenArguments = ["--off-screen", "--test-port", $"{port}"] };

    public ScreenPage(int port)
    {
        using var web = new HttpClient(); string? at = null;
        Check.Soon(() =>
        {
            try { at = JsonNode.Parse(web.GetStringAsync($"http://127.0.0.1:{port}/json").Result)!.AsArray().FirstOrDefault(t => (string?)t!["type"] == "page" && ((string?)t["url"])!.StartsWith("https://jarvis.screen/"))?["webSocketDebuggerUrl"]?.GetValue<string>(); }
            catch (AggregateException) { }
            return at is not null;
        }, "the screen did not open its page", 40000);
        _to.ConnectAsync(new(at!), default).Wait();
        Wait("document.getElementById('nav')?.children.length > 5", "the screen did not get its state");
        Eval("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done(1))))"); // it has been painted
    }

    JsonNode Call(string method, object args)
    {
        int id = ++_id;
        _to.SendAsync(JsonSerializer.SerializeToUtf8Bytes(new { id, method, @params = args }), WebSocketMessageType.Text, true, default).Wait();
        while (true)
        {
            using var all = new MemoryStream(); var part = new byte[65536]; WebSocketReceiveResult r;
            do { var got = _to.ReceiveAsync(part, default); if (!got.Wait(30000)) throw new CheckFailed("the page does not answer"); r = got.Result; all.Write(part, 0, r.Count); } while (!r.EndOfMessage);
            var m = JsonNode.Parse(Encoding.UTF8.GetString(all.ToArray()))!;
            if ((int?)m["id"] == id) return m["result"] ?? throw new CheckFailed(m.ToJsonString());
        }
    }
    public JsonNode? Eval(string js)
    {
        var r = Call("Runtime.evaluate", new { expression = js, returnByValue = true, awaitPromise = true });
        return r["exceptionDetails"] is { } e ? throw new CheckFailed($"page error: {e.ToJsonString()}") : r["result"]!["value"];
    }
    public string Text(string id = "main") => (string?)Eval($"document.getElementById('{id}').innerText") ?? "";
    public void Wait(string js, string why, int ms = 20000) => Check.Soon(() => (bool?)Eval($"!!({js})") == true, why, ms);
    public void Sees(string text, string id = "main", int ms = 20000)
    {
        try { Wait($"document.getElementById('{id}').innerText.includes({JsonSerializer.Serialize(text)})", "", ms); }
        catch (CheckFailed) { throw new CheckFailed($"the screen does not show '{text}' in {id}, but: {Text(id)} | said: {Text("said")}"); }
    }
    /// <summary>Presses a button by its words, with a real mouse press at its place on the page.</summary>
    public void Press(string words, string id = "main", int nth = 0)
    {
        var js = $"[...document.getElementById('{id}').querySelectorAll('button')].filter(b => !b.disabled && !b.hidden && b.innerText.trim().startsWith({JsonSerializer.Serialize(words)}))[{nth}]";
        Wait(js, $"there is no button '{words}' in {id}: {Text(id)}");
        if (id == "waiting") Thread.Sleep(700); // the page ignores a press just after its list changed
        var at = Eval($"(() => {{ const b = {js}; b.scrollIntoView({{block:'center'}}); const r = b.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }})()")!.AsArray();
        foreach (var type in (string[])["mousePressed", "mouseReleased"]) Call("Input.dispatchMouseEvent", new { type, x = (double)at[0]!, y = (double)at[1]!, button = "left", clickCount = 1 });
    }
    public void PressHead(string id) { Wait($"!document.getElementById('{id}').hidden", $"{id} is hidden"); Eval($"document.getElementById('{id}').click()"); }
    public void Go(string area) => Press(area, "nav");
    /// <summary>Types into a field, key by key as far as the page can tell.</summary>
    public void Type(string field, string text)
    {
        var box = $"document.querySelector('input[data-key=\"{field}\"]')";
        Wait(box, $"there is no field {field}");
        Eval($"{box}.focus(); {box}.select()");
        Call("Input.insertText", new { text });
    }
    public void Picture(string file) => File.WriteAllBytes(file, Convert.FromBase64String((string)Call("Page.captureScreenshot", new { format = "png" })["data"]!));
    public void Dispose() => _to.Dispose();
}
