using System.ComponentModel;
using System.Runtime.InteropServices;

namespace Jarvis.Core;

/// <summary>A Windows Job Object. Ending it ends every process in it, including ones they started.</summary>
sealed class JobObject : IDisposable
{
    [StructLayout(LayoutKind.Sequential)]
    struct Basic { public long A, B; public uint LimitFlags; public nuint Min, Max; public uint ActiveLimit; public nuint Affinity; public uint Priority, Scheduling; }
    [StructLayout(LayoutKind.Sequential)]
    struct Extended { public Basic Basic; public ulong R, W, O, Rt, Wt, Ot; public nuint ProcessMemory, JobMemory, PeakProcess, PeakJob; }
    [StructLayout(LayoutKind.Sequential)]
    struct Accounting { public long U, K, Pu, Pk; public uint Faults, Total, Active, Terminated; }

    [DllImport("kernel32", SetLastError = true)] static extern nint CreateJobObjectW(nint attributes, nint name);
    [DllImport("kernel32", SetLastError = true)] static extern bool SetInformationJobObject(nint job, int kind, ref Extended info, int size);
    [DllImport("kernel32", SetLastError = true)] static extern bool QueryInformationJobObject(nint job, int kind, out Accounting info, int size, nint got);
    [DllImport("kernel32", SetLastError = true)] static extern bool AssignProcessToJobObject(nint job, nint process);
    [DllImport("kernel32", SetLastError = true)] static extern bool TerminateJobObject(nint job, uint code);
    [DllImport("kernel32")] static extern bool CloseHandle(nint h);

    readonly object _use = new();
    nint _h;

    public JobObject()
    {
        _h = CreateJobObjectW(0, 0);
        if (_h == 0) throw new Win32Exception();
        var info = new Extended { Basic = { LimitFlags = 0x2000 } }; // end everything when the last handle closes, so also if Core is killed
        if (!SetInformationJobObject(_h, 9, ref info, Marshal.SizeOf<Extended>())) throw new Win32Exception();
    }

    public void Add(nint process) { lock (_use) if (!AssignProcessToJobObject(_h, process)) throw new Win32Exception(); }
    public void End() { lock (_use) if (_h != 0) TerminateJobObject(_h, 1); }

    /// <summary>Processes still alive in it, as counted by Windows.</summary>
    public int Active
    {
        get
        {
            lock (_use)
            {
                if (_h == 0) return 0;
                if (!QueryInformationJobObject(_h, 1, out var a, Marshal.SizeOf<Accounting>(), 0)) throw new Win32Exception();
                return (int)a.Active;
            }
        }
    }
    public void Dispose() { lock (_use) { if (_h != 0) CloseHandle(_h); _h = 0; } }
}
