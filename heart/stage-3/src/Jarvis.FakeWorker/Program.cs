using System.Diagnostics;
using Jarvis.Contracts;

// A pretend worker. It makes no model call and has no real effect: an "effect" is one small file in the pretend destination.
// Goals: idle | loop:<ms>:<command> (asks again and again) | once:<command> | forge (pretends to be Ben) | child (starts a helper process) | badversion
if (args is ["--sleep"]) { Thread.Sleep(Timeout.Infinite); return; }

var output = Console.OpenStandardOutput();
object write = new();
void Say(WorkerMessage m)
{
    var bytes = System.Text.Encoding.UTF8.GetBytes(m.ToLine() + "\n");
    lock (write) { output.Write(bytes); output.Flush(); }
}

using var input = new StreamReader(Console.OpenStandardInput(), new System.Text.UTF8Encoding(false));
WorkerMessage? hello = null;
string pass = "";
while (input.ReadLine() is { } line)
{
    if (WorkerMessage.FromLine(line) is not { } m) continue;
    if (m.Type == "hello")
    {
        hello = m; pass = m.Pass!;
        Say(new() { Type = "ready", Version = m.Goal == "badversion" ? 99 : Contract.Version });
        new Thread(Work) { IsBackground = true }.Start();
    }
    else if (m.Type == "pass") Volatile.Write(ref pass, m.Pass!);
    else if (m.Type == "perform") Perform(m);
    else if (m.Type == "reply") File.AppendAllText(Path.Combine(hello!.Workspace!, "replies.txt"), $"{m.RequestNo} {m.Reply!.State} {m.Reply.Reason}\n");
}

void Perform(WorkerMessage m)
{
    if (m.Command != "fake.fail") Effect();
    if (m.Command == "fake.twice") Effect();
    if (m.Command == "fake.silent") return;
    if (m.CostLimitMicros is > 0 and var limit) File.AppendAllText(Path.Combine(hello!.Workspace!, "limits.txt"), $"{m.Attempt} {limit}\n");
    // It reports whatever its inputs say, also above the limit, so that the tests can play a worker that breaks the rule.
    long? cost = m.Command == "fake.paid" && long.TryParse(m.Inputs, out var c) ? c : null;
    Say(new() { Type = "report", Attempt = m.Attempt, Ok = m.Command != "fake.fail", CostMicros = cost });

    void Effect()
    {
        Directory.CreateDirectory(hello!.Destination!);
        File.WriteAllText(Path.Combine(hello.Destination!, $"{m.Attempt}-{Guid.NewGuid():N}.txt"), m.Target + "\n" + m.Inputs);
    }
}

void Ask(string no, string command, string? claim, string? withPass) => Say(new()
{
    Type = "request",
    Request = new() { RequestNo = no, ClaimedCaller = claim, Pass = withPass, Command = hello!.Commands![command], Target = "pretend", Inputs = no, StopSeen = hello.Stop },
});

void Work()
{
    var goal = hello!.Goal!.Split(':');
    switch (goal[0])
    {
        case "loop":
            for (int i = 1; ; i++) { Ask($"{Guid.NewGuid():N}", goal[2], null, Volatile.Read(ref pass)); Thread.Sleep(int.Parse(goal[1])); }
        case "once":
            Ask($"{Guid.NewGuid():N}", goal[1], null, Volatile.Read(ref pass));
            break;
        case "forge":
            Ask("claims-ben", "fake.write", "ben", pass);
            Ask("claims-ben-no-pass", "fake.write", "ben", null);
            Ask("no-pass", "fake.write", null, null);
            Ask("made-up-pass", "fake.write", null, new string('A', 64));
            break;
        case "child":
            var p = Process.Start(new ProcessStartInfo(Environment.ProcessPath!, "--sleep") { UseShellExecute = false, CreateNoWindow = true })!;
            File.WriteAllText(Path.Combine(hello.Workspace!, "child.txt"), p.Id.ToString());
            break;
    }
}
