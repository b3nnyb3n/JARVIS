"""Owner review for a local public Skills export. File work stays on the packet worker."""
from queue import Empty, Queue
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText


class PacketReview:
    def __init__(self):
        self.requests = Queue()

    def request(self, destination, rows):
        answer = Queue(maxsize=1)
        self.requests.put((destination, rows, answer))
        if not answer.get():
            raise ValueError('Packet creation cancelled before publishing.')

    def poll(self, studio):
        try:
            destination, rows, answer = self.requests.get_nowait()
        except Empty:
            return
        approved = False
        window = None
        try:
            studio.app.skills_scope()
            if studio.skills_session != studio.app.session:
                return
            window = tk.Toplevel(studio.host)
            window.title('Review public sources')
            window.transient(studio.host.winfo_toplevel())
            ttk.Label(window, text='Create local skill-authoring package in '+str(destination),
                      wraplength=660).pack(anchor='w', padx=10, pady=8)
            view = ScrolledText(window, width=82, height=17, wrap='word')
            view.pack(fill='both', expand=True, padx=10)
            for row in rows:
                view.insert('end', row+'\n')
            if not rows:
                view.insert('end','Brief only. No source files selected.')
            view.configure(state='disabled')
            def confirm():
                nonlocal approved
                studio.app.skills_scope()
                approved = studio.app.session == studio.skills_session
                window.destroy()
            buttons = ttk.Frame(window)
            buttons.pack(fill='x', padx=10, pady=8)
            ttk.Button(buttons,text='Back to editing',command=window.destroy).pack(side='left')
            ttk.Button(buttons,text='Sources are public and shareable · Create package',
                       command=confirm).pack(side='right')
            window.grab_set()
            window.wait_window()
        finally:
            answer.put(approved)
            if window is not None and window.winfo_exists():
                window.destroy()
