"""On-demand Windows network diagnostics for the local Workbench."""
import ipaddress
import re
import socket
import subprocess
import threading
import time
from datetime import datetime
from queue import Empty, Queue
from tkinter import StringVar, ttk
from tkinter.scrolledtext import ScrolledText
from .windows_tool_registry import _system_directory


REPORTS = {
    'Adapters': [('ipconfig.exe', '/all')],
    'Known devices': [('netsh.exe', 'interface', 'ipv4', 'show', 'neighbors'),
                      ('netsh.exe', 'interface', 'ipv6', 'show', 'neighbors')],
    'Connections': [('netstat.exe', '-ano')],
}


def local_report(name):
    output = []
    for exe, *args in REPORTS[name]:
        process = subprocess.run([str(_system_directory()/exe), *args], stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15,
                                 creationflags=subprocess.CREATE_NO_WINDOW)
        message = process.stdout.decode('oem', errors='replace').strip()
        if process.returncode:
            message = f'{exe} exited with code {process.returncode}.\n'+message
        output.append(message or 'No entries returned.')
    return '\n\n'.join(output)


def endpoint(host, port):
    host = host.strip()
    if host.startswith('[') and host.endswith(']'):
        host = host[1:-1]
    try:
        host = str(ipaddress.ip_address(host))
    except ValueError:
        host = host.removesuffix('.').encode('idna').decode('ascii')
        if len(host)>253 or not all(re.fullmatch(r'[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?', part)
                                   for part in host.split('.')):
            raise ValueError('Enter one IP address or hostname.')
    port = port.strip()
    if not re.fullmatch('[0-9]{1,5}', port) or not 1 <= int(port) <= 65535:
        raise ValueError('Enter one TCP port from 1 to 65535.')
    return host, int(port)


def tcp_check(host, port):
    # One operator-selected destination; send no application data.
    family, kind, proto, _, address = socket.getaddrinfo(host,port,type=socket.SOCK_STREAM)[0]
    with socket.socket(family,kind,proto) as sock:
        sock.settimeout(4)
        started = time.monotonic()
        try:
            sock.connect(address)
        except ConnectionRefusedError:
            return f'{host} ({address[0]}) · TCP {port}\nConnection refused.'
        except TimeoutError:
            return f'{host} ({address[0]}) · TCP {port}\nNo response within four seconds.'
        elapsed = round((time.monotonic()-started)*1000)
    return f'{host} ({address[0]}) · TCP {port}\nConnected in {elapsed} ms.'


class NetworkPanel(ttk.Frame):
    def __init__(self, parent, activation):
        super().__init__(parent, padding=8)
        self.activation = activation
        self.results = Queue()
        self.running = False
        self.tools = {}
        bar = ttk.Frame(self)
        bar.pack(anchor='w')
        for name in REPORTS:
            button = ttk.Button(bar,text=name,command=lambda n=name:self.start(n))
            button.pack(side='left',padx=(0,6))
            self.tools[name] = button
        self.toolkit_button = ttk.Button(bar, text='Open NETworkManager', command=self.open_toolkit)
        self.toolkit_button.pack(side='left', padx=6)
        ttk.Label(self,text='Known devices shows the IPv4 and IPv6 neighbors Windows has recorded.').pack(anchor='w',pady=5)
        form = ttk.LabelFrame(self,text='Check a TCP connection',padding=6)
        form.pack(fill='x')
        ttk.Label(form,text='Host or IP').pack(side='left')
        self.host = ttk.Entry(form,width=27)
        self.host.pack(side='left',padx=6)
        ttk.Label(form,text='Port').pack(side='left')
        self.port = ttk.Entry(form,width=7)
        self.port.pack(side='left',padx=6)
        self.tools['TCP check'] = ttk.Button(form,text='Check connection',command=lambda:self.start('TCP check'))
        self.tools['TCP check'].pack(side='left')
        self.status = StringVar(value='Select a report or enter one host and port.')
        ttk.Label(self,textvariable=self.status).pack(anchor='w',pady=5)
        self.output = ScrolledText(self,wrap='none',height=9,state='disabled')
        self.output.pack(fill='both',expand=True)
        horizontal = ttk.Scrollbar(self,orient='horizontal',command=self.output.xview)
        horizontal.pack(fill='x')
        self.output.configure(xscrollcommand=horizontal.set)

    def open_toolkit(self):
        from .portable_network import open_toolkit
        try:
            open_toolkit(self.activation)
            self.status.set('NETworkManager opened in its own window.')
        except (OSError, RuntimeError, ValueError) as exc:
            self.status.set('Could not open NETworkManager. ' + str(exc))

    def start(self,name):
        if self.running:
            return
        try:
            self.activation.check_operator_tools()
            args = endpoint(self.host.get(),self.port.get()) if name=='TCP check' else (name,)
        except (ValueError, OSError, RuntimeError) as exc:
            self.status.set(str(exc))
            return
        self.running = True
        for button in self.tools.values():
            button.configure(state='disabled')
        self.status.set(name+' · running')
        def work():
            try:
                data = tcp_check(*args) if name=='TCP check' else local_report(*args)
            except (OSError, subprocess.SubprocessError) as exc:
                data = str(exc)
            self.results.put((name,data))
        threading.Thread(target=work,daemon=True,name='jarvis-network-diagnostic').start()
        self.after(80,self.poll)

    def poll(self):
        try:
            name,data = self.results.get_nowait()
        except Empty:
            self.after(80,self.poll)
            return
        self.output.configure(state='normal')
        self.output.delete('1.0','end')
        self.output.insert('1.0',data)
        self.output.configure(state='disabled')
        self.status.set(name+' · '+datetime.now().astimezone().strftime('%H:%M:%S %Z'))
        self.running = False
        for button in self.tools.values():
            button.configure(state='normal')
