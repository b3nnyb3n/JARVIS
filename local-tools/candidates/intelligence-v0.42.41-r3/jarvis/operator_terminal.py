"""Interactive Windows shells launched explicitly by the operator."""
import subprocess
from datetime import datetime
from pathlib import Path
from tkinter import StringVar, ttk

from .windows_tool_registry import resolve_tool


def shell_path(name):
    if name == 'PowerShell':
        try:
            return resolve_tool('pwsh')
        except FileNotFoundError:
            return resolve_tool('powershell')
    if name == 'Command Prompt':
        return resolve_tool('cmd')
    raise ValueError('Unknown terminal shell.')


def open_client(shell_args, directory):
    try:
        terminal = resolve_tool('terminal')
        subprocess.Popen([str(terminal), '-w', 'new', 'new-tab', '-d', str(directory), *shell_args],
                         cwd=directory)
        return 'Windows Terminal'
    except OSError:
        subprocess.Popen(shell_args, cwd=directory, creationflags=subprocess.CREATE_NEW_CONSOLE)
        return 'Windows console'


class TerminalPanel(ttk.Frame):
    def __init__(self,parent,activation):
        super().__init__(parent,padding=10)
        self.activation = activation
        self.directory = Path.home()
        ttk.Label(self,text='Open an interactive shell in its own Windows window.').pack(anchor='w')
        ttk.Label(self,text='Starting folder: '+str(self.directory)).pack(anchor='w',pady=(4,8))
        row = ttk.Frame(self)
        row.pack(anchor='w')
        self.shells = {}
        for name in ('PowerShell','Command Prompt'):
            button = ttk.Button(row,text='Open '+name,command=lambda n=name:self.open(n))
            button.pack(side='left',padx=(0,6))
            self.shells[name] = button
        self.message = StringVar()
        ttk.Label(self,textvariable=self.message).pack(anchor='w',pady=6)

    def open(self,name):
        try:
            self.activation.check_operator_tools()
            client = open_client([str(shell_path(name))],self.directory)
        except (OSError,RuntimeError,ValueError) as exc:
            self.message.set('Could not open '+name+'. '+str(exc))
            return
        self.message.set(name+' launch requested in '+client+' at '+datetime.now().strftime('%H:%M:%S')+'.')
