"""Resolve Windows Workbench tools independently of the launching shell's PATH."""
import ctypes
import os
from pathlib import Path
import sys


SYSTEM_TOOLS = {
    'powershell': ('Windows PowerShell', 'WindowsPowerShell/v1.0/powershell.exe'),
    'cmd': ('Command Prompt', 'cmd.exe'),
    'tasklist': ('Process list', 'tasklist.exe'),
    'sc': ('Service Control', 'sc.exe'),
    'systeminfo': ('System information', 'systeminfo.exe'),
    'where': ('Windows executable lookup', 'where.exe'),
    'findstr': ('Windows text search', 'findstr.exe'),
    'robocopy': ('Robocopy', 'robocopy.exe'),
    'tar': ('Windows archive utility', 'tar.exe'),
    'curl': ('Windows curl', 'curl.exe'),
    'whoami': ('Windows identity', 'whoami.exe'),
}
APPLICATIONS = {
    'pwsh': 'PowerShell 7', 'terminal': 'Windows Terminal', 'python': 'Python',
    'git': 'Git for Windows', 'rg': 'ripgrep', 'ffmpeg': 'FFmpeg', 'ffprobe': 'ffprobe',
    'winget': 'Windows Package Manager',
}


def _system_directory():
    buffer = ctypes.create_unicode_buffer(32768)
    length = ctypes.windll.kernel32.GetSystemDirectoryW(buffer, len(buffer))
    if not 0 < length < len(buffer):
        raise OSError('Windows did not provide its system directory.')
    return Path(buffer.value)


def _candidates(key):
    if key in SYSTEM_TOOLS:
        yield _system_directory() / SYSTEM_TOOLS[key][1]
        return
    local = Path(os.environ['LOCALAPPDATA'])
    apps = local / 'Microsoft' / 'WindowsApps'
    packages = local / 'Microsoft' / 'WinGet' / 'Packages'
    programs = Path(os.environ['ProgramFiles'])
    if key == 'pwsh':
        yield programs / 'PowerShell/7/pwsh.exe'
        yield apps / 'Microsoft.PowerShell_8wekyb3d8bbwe/pwsh.exe'
        yield apps / 'pwsh.exe'
    elif key == 'terminal':
        yield apps / 'Microsoft.WindowsTerminal_8wekyb3d8bbwe/wt.exe'
        yield apps / 'wt.exe'
    elif key == 'winget':
        yield apps / 'winget.exe'
    elif key == 'python':
        # The workspace virtual environment records its base interpreter.
        yield Path(sys.base_prefix) / 'python.exe'
    elif key == 'git':
        yield programs / 'Git/cmd/git.exe'
        yield local / 'Programs/Git/cmd/git.exe'
    elif key == 'rg':
        yield local / 'Microsoft/WinGet/Links/rg.exe'
        yield from sorted(packages.glob('BurntSushi.ripgrep.MSVC_*/ripgrep-*/rg.exe'), reverse=True)
        yield from sorted(packages.glob('BurntSushi.ripgrep.MSVC_*/rg.exe'), reverse=True)
    elif key in ('ffmpeg', 'ffprobe'):
        yield from sorted(packages.glob('yt-dlp.FFmpeg_*/ffmpeg-*/bin/' + key + '.exe'), reverse=True)


def resolve_tool(key):
    """Return an installed executable or application alias from its registered location."""
    if key not in SYSTEM_TOOLS and key not in APPLICATIONS:
        raise ValueError('Unknown Windows tool: ' + str(key))
    for path in _candidates(key):
        if path.is_absolute() and path.is_file():
            return path
    raise FileNotFoundError('Windows tool is unavailable: ' + key)


def tool_status():
    names = {key: spec[0] for key, spec in SYSTEM_TOOLS.items()}
    names.update(APPLICATIONS)
    statuses = []
    for key, name in names.items():
        try:
            path = str(resolve_tool(key))
        except OSError:
            path = None
        statuses.append(dict(key=key, name=name, path=path, available=path is not None))
    return statuses
