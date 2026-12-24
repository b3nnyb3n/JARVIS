using System.Reflection;
using System.Windows.Forms;
using Jarvis.Core;

namespace Jarvis.Tests;

/// <summary>
/// A real Core with the real tray on its own window thread. Clicks are sent to that thread the way Windows does, one after the other.
/// The mouse itself is not covered. Reached by reflection, so the same test also runs against older code.
/// </summary>
sealed class TrayRig : IDisposable
{
    const BindingFlags Any = BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic;
    static readonly Type Kind = Type.GetType("Jarvis.Host.Tray, Jarvis.Host", true)!, PressKind = Type.GetType("Jarvis.Host.Press, Jarvis.Host", true)!;
    readonly Thread _thread;
    ApplicationContext _tray = null!;
    Control _ui = null!;
    public Rig R { get; }

    public TrayRig(string dir, Func<CoreOptions, CoreOptions>? with = null)
    {
        Thread? window = null;
        R = new Rig(dir, core =>
        {
            Exception? fault = null;
            var up = new ManualResetEventSlim();
            window = new(() =>
            {
                try
                {
                    _tray = (ApplicationContext)Activator.CreateInstance(Kind, core, Activator.CreateInstance(PressKind, true), false, null)!;
                    Kind.GetProperty("Quiet", Any)?.SetValue(_tray, true);
                    _ui = Get<Control>("_ui");
                }
                catch (Exception e) { fault = e; up.Set(); return; }
                _ui.BeginInvoke(up.Set);
                Application.Run(_tray);
            }) { IsBackground = true, Name = "window" };
            window.SetApartmentState(ApartmentState.STA);
            window.Start();
            up.Wait();
            return fault is null ? Get<Connection>("_ben") : throw fault;
        }, with);
        _thread = window!;
    }

    T Get<T>(string field) => (T)Kind.GetField(field, Any)!.GetValue(_tray)!;
    /// <summary>The last message the tray showed.</summary>
    public string Said => Get<string>("_last");
    /// <summary>Set once the tray has closed because Ben chose to go back to a backup.</summary>
    public string? Restore => (string?)Kind.GetProperty("Restore")!.GetValue(_tray);
    public bool Closed => _thread.Join(0);
    public void Click(string item) => _ui.BeginInvoke(() => Get<List<ToolStripMenuItem>>("_items").Single(i => i.Text!.StartsWith(item)).PerformClick());

    public void Dispose()
    {
        try { _ui.BeginInvoke(_tray.ExitThread); } catch (InvalidOperationException) { } // it has closed already
        _thread.Join(20000);
        R.Dispose();
    }
}
