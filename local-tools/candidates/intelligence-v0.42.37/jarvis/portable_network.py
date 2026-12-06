"""Launch the portable operator toolkit from its installed release directory."""
import hashlib
import subprocess


VERSION = '2026.11.15.0'
BINARIES = {
    'NETworkManager.exe': '553f47b77358f7b4030f82f4a75f46a77266dd14438fae7963be26e93dbe9e14',
    'NETworkManager.dll': '7e873fdab10642d9db53df60f7337030dd73cdc3bd691ada91f0de91e1d07116',
}


def installed_toolkit(release):
    folder = release.parents[2] / 'local-tools/network-tools' / ('NETworkManager-' + VERSION)
    for name, expected in BINARIES.items():
        path = folder / name
        if path.resolve() != path:
            raise ValueError('The installed toolkit location changed.')
        with path.open('rb') as stream:
            if hashlib.file_digest(stream, 'sha256').hexdigest() != expected:
                raise ValueError('The installed toolkit has changed. Check its GitHub release.')
    return folder / 'NETworkManager.exe'


def open_toolkit(activation):
    activation.check_operator_tools()
    executable = installed_toolkit(activation.release)
    return subprocess.Popen([str(executable)], cwd=executable.parent)
