"""Registered Windows recipes and the held, owner-only shell adapter."""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import tempfile
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from .managed_job import OwnedJob


MAX_LOG = 4 * 1024 * 1024
OWNER_SHELL_RELEASED = False
DISK_REPORT = """
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$drives = foreach ($drive in [IO.DriveInfo]::GetDrives()) {
    if ($drive.DriveType -eq [IO.DriveType]::Fixed -and $drive.IsReady) {
        [pscustomobject]@{ drive = $drive.Name; bytes = $drive.TotalSize; free = $drive.AvailableFreeSpace }
    }
}
ConvertTo-Json -InputObject @($drives) -Compress
"""


@dataclass(frozen=True)
class OwnerCommand:
    """Construct only at the human confirmation control, never from a model/tool request."""
    text: str


def _environment(system, scratch):
    return {
        "SystemRoot": str(system), "WINDIR": str(system), "SystemDrive": system.drive,
        "ComSpec": str(system / "System32" / "cmd.exe"),
        "PATH": os.pathsep.join(str(p) for p in (system / "System32", system,
                                  system / "System32" / "WindowsPowerShell" / "v1.0")),
        "TEMP": str(scratch), "TMP": str(scratch),
    }


def _execute(executable, args, cwd, scratch, cancel):
    if cancel.is_set():
        raise InterruptedError("Windows job cancelled.")
    log = scratch / "command.log"
    system = Path(os.environ["SystemRoot"])
    deadline = time.monotonic() + 60
    job = OwnedJob(limit_mib=512)
    try:
        job.start(executable, args, cwd, _environment(system, scratch), log)
        while job.alive():
            if cancel.wait(.1):
                raise InterruptedError("Windows job cancelled.")
            if time.monotonic() >= deadline:
                raise TimeoutError("Windows job exceeded sixty seconds.")
            if log.stat().st_size > MAX_LOG:
                raise RuntimeError("Windows job reached its output limit.")
    finally:
        receipt = job.close()
        if not receipt.get("verified"):
            raise RuntimeError("Windows job could not confirm process cleanup.")
    if cancel.is_set():
        raise InterruptedError("Windows job cancelled.")
    if log.stat().st_size > MAX_LOG:
        raise RuntimeError("Windows job reached its output limit.")
    if receipt.get("exit_code") != 0:
        raise RuntimeError(f"Windows command exited with code {receipt.get('exit_code')}.")
    return log, receipt


def run_windows(capability: str, command: OwnerCommand | None, outdir: Path,
                cancel: threading.Event) -> tuple[str, list[Path]]:
    """Return a fixed Windows report or execute an explicitly reviewed owner input."""
    general = capability in ("windows.powershell", "windows.cmd")
    if not general and capability not in ("windows.report", "windows.version"):
        raise ValueError("Unknown Windows capability.")
    if general:
        if not OWNER_SHELL_RELEASED:
            raise PermissionError("Owner-authored Windows commands are held in this release.")
        if not isinstance(command, OwnerCommand) or not isinstance(command.text, str):
            raise PermissionError("A command reviewed at the owner control is required.")
        if (not command.text.strip() or len(command.text.encode("utf-8")) > 16_384 or
                any(ord(c) < 32 and c not in "\r\n\t" for c in command.text)):
            raise ValueError("The reviewed Windows command is empty, oversized or contains control characters.")
    elif command not in (None, ""):
        raise ValueError("This fixed recipe takes no command input.")
    if ctypes.windll.shell32.IsUserAnAdmin():
        raise PermissionError("Start the workbench with a standard Windows token to use Windows tools.")

    system32 = Path(os.environ["SystemRoot"]) / "System32"
    outdir = Path(outdir).resolve(strict=True)
    use_ps = capability in ("windows.report", "windows.powershell")
    binary = system32 / ("WindowsPowerShell/v1.0/powershell.exe" if use_ps else "cmd.exe")
    if not binary.is_absolute() or not binary.is_file():
        raise RuntimeError("The registered Windows shell is unavailable.")
    with tempfile.TemporaryDirectory(prefix="win-", dir=outdir) as temp:
        scratch = Path(temp)
        if use_ps:
            args = ["-NoLogo", "-NoProfile", "-NonInteractive"]
            if general:
                script = scratch / "owner.ps1"
                script.write_text(command.text, encoding="utf-8-sig")
                args.extend(["-File", str(script)])
            else:
                args.extend(["-Command", DISK_REPORT])
        else:
            args = ["/D", "/Q", "/C", "ver"]
            if general:
                script = scratch / "owner.cmd"
                codepage = ctypes.windll.kernel32.GetOEMCP()
                script.write_text(command.text + "\n", encoding=f"cp{codepage}")
                args[-1] = str(script.relative_to(outdir))
        log, receipt = _execute(binary, args, outdir, scratch, cancel)
        artifacts = scratch / "published"
        artifacts.mkdir()
        if capability == "windows.report":
            volumes = json.loads(log.read_text(encoding="utf-8-sig"))
            if not isinstance(volumes, list) or any(
                    not isinstance(row, dict) or not isinstance(row.get("drive"), str)
                    or type(row.get("bytes")) is not int or type(row.get("free")) is not int
                    or not 0 <= row["free"] <= row["bytes"] for row in volumes):
                raise RuntimeError("PowerShell returned an invalid volume report.")
            output = artifacts / "disk-report.json"
            output.write_text(json.dumps(volumes, indent=2) + "\n", encoding="utf-8")
            summary = f"Read capacity and available bytes for {len(volumes)} fixed volumes."
        else:
            output = artifacts / ("version.txt" if capability == "windows.version" else "command.log")
            log.rename(output)
            if general:
                summary = "Reviewed Windows command completed."
            else:
                summary = output.read_bytes().decode(f"cp{ctypes.windll.kernel32.GetOEMCP()}", "replace").strip()
                if not summary:
                    raise RuntimeError("Command Prompt returned an empty version.")
        manifest = artifacts / "execution.json"
        identity = hashlib.sha256(command.text.encode("utf-8")).hexdigest() if general else None
        manifest.write_text(json.dumps({"capability": capability, "executable": str(binary),
                                       "command_sha256": identity, "process": receipt},
                                      indent=2) + "\n", encoding="utf-8")
        if cancel.is_set():
            raise InterruptedError("Windows job cancelled.")
        result = outdir / "windows"
        artifacts.rename(result)
        return summary, [result / output.name, result / manifest.name]
