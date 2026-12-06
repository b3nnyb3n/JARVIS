"""Select saved file-search lines for a single Conversation turn."""
from dataclasses import dataclass
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText

from . import conversation_reports as reports, conversation_search as search
from .state import question_bytes_limit, require
from .conversation_working_set import REPORT_TYPES, WorkingSet
from .terminal_capture import check_scope as check_report_scope


def numbered_rows(content):
    rows = {}
    for row in content.removesuffix('\n').split('\n')[1:]:
        number, sep, text = row.partition(': ')
        require(sep and number.isascii() and number.isdecimal() and int(number) > 0
                and int(number) not in rows, 'The saved search contains an invalid line number.')
        rows[int(number)] = text
    return rows


@dataclass(frozen=True)
class Selection:
    job_id: str
    origin: tuple
    slot: str
    numbers: tuple
    excerpt: str
    project_hit: tuple | None = None


class MatchReply:
    def __init__(self, panel):
        self.panel = panel
        self.app = panel.app
        self.selection = None
        self.bar = ttk.Frame(self.app.prompt.master)
        self.caption = ttk.Label(self.bar, wraplength=600)
        self.caption.pack(side='left', fill='x', expand=True)
        ttk.Button(self.bar, text='Remove', command=self.clear).pack(side='right')
        self.preview_button = ttk.Button(self.bar, text='Preview excerpt', command=self.preview_excerpt)
        self.preview_button.pack(side='right', padx=4)
        self.working = WorkingSet(self)
        self.pin_button_bar = ttk.Button(self.bar, text='Pin', command=self.pin_staged)
        self.pin_button_bar.pack(side='right', padx=4)

    def clear(self):
        self.selection = None
        self.bar.pack_forget()

    def preview_excerpt(self):
        value = self.selection
        if value is None:
            return
        try:
            self.question('?')
        except (OSError, RuntimeError, ValueError) as exc:
            self.app.status.set(str(exc))
            return
        prior = self.panel.search_viewer
        if prior and prior.winfo_exists():
            prior.destroy()
        win = self.panel.search_viewer = tk.Toplevel(self.app.root)
        win.transient(self.app.root)
        win.title('Excerpt attached to your next reply')
        win.bind('<Escape>', lambda _: win.destroy())
        body = ScrolledText(win, height=14, width=80, wrap='word')
        body.pack(fill='both', expand=True)
        body.insert('1.0', value.excerpt)
        body.configure(state='disabled')
        body.focus_set()

    def rows(self, job):
        return numbered_rows(reports.read_output(self.panel.jobs, job))

    def content(self, job, numbers, rows):
        require(numbers and all(n in rows for n in numbers), 'Select at least one saved matching line.')
        name = Path(job['inputs']['file']).name
        label = f'{name} · lines ' + ', '.join(map(str, numbers))
        quoted = '\n'.join(f'| {n}: {rows[n]}' for n in numbers)
        return reports.SELECTED_MATCHES + label + '\n' + quoted

    def selection_for(self, job, numbers):
        return Selection(job['id'], search.binding(self.app), self.app.slot(), numbers,
                         self.content(job, numbers, self.rows(job)))

    def report_selection(self, job):
        origin, slot = search.binding(self.app), self.app.slot()
        check_report_scope(self.app, origin)
        require(job['capability'] in REPORT_TYPES, 'Choose a saved report, search comparison or delivered review.')
        draft = self.panel.report_draft(job, slot, '?')
        parsed = reports.unpack(draft)
        require(parsed is not None, 'Choose an eligible conversation model to use this report.')
        return Selection(job['id'], origin, slot, (), parsed[2])

    def stage(self, value):
        self.packet(value, self.app.prompt.get('1.0', 'end-1c').strip() or '?')
        self.selection = value
        self.pin_button_bar.configure(state='normal' if value.project_hit is None else 'disabled')
        self.caption.configure(text=value.excerpt.split('\n', 1)[0])
        self.bar.pack(before=self.app.prompt, fill='x')
        self.app.show_page('Command')
        self.app.status.set('Add your question and press Send.')
        self.app.prompt.focus_set()

    def pin_staged(self):
        try:
            require(self.selection is not None, 'Select matching lines first.')
            if self.selection.numbers:
                self.working.pin(self.selection)
            else:
                self.working.pin_report(self.selection.job_id)
        except (OSError, RuntimeError, ValueError) as exc:
            self.app.status.set(str(exc))

    def open(self, key):
        try:
            job = self.panel.selected(key)
            require(job['capability'] == search.CAPABILITY, 'Choose a completed file search.')
            rows = self.rows(job)
        except (ValueError, OSError, RuntimeError) as exc:
            self.app.status.set(str(exc))
            return
        origin = search.binding(self.app)
        slot = self.app.slot()
        prior = self.panel.search_viewer
        if prior and prior.winfo_exists():
            prior.destroy()
        parent = self.panel.saved_results.window or self.app.root
        self.panel.search_viewer = win = tk.Toplevel(parent)
        win.transient(parent)
        win.title('Use in reply | ' + Path(job['inputs']['file']).name)
        win.geometry('780x400')
        win.bind('<Escape>', lambda _: win.destroy())
        frame = ttk.Frame(win, padding=10)
        frame.pack(fill='both', expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)
        ttk.Label(frame, text='Click each matching line to include it. Click again to remove it.'
                  if rows else 'No matching lines in this search.').grid(row=0, column=0, sticky='w', pady=(0, 6))
        self.listbox = box = tk.Listbox(frame, selectmode='multiple', exportselection=False)
        box.grid(row=1, column=0, sticky='nsew')
        vertical = ttk.Scrollbar(frame, command=box.yview)
        vertical.grid(row=1, column=1, sticky='ns')
        horizontal = ttk.Scrollbar(frame, orient='horizontal', command=box.xview)
        horizontal.grid(row=2, column=0, sticky='ew')
        box.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        numbers = tuple(rows)
        for n, line in rows.items():
            box.insert('end', f'{n}: {line}')
        status = tk.StringVar(win, value='0 lines selected')
        ttk.Label(frame, textvariable=status, wraplength=530).grid(row=3, column=0, sticky='w')

        def attach(pin=False):
            try:
                search.check_scope(self.app, origin)
                require(not self.app.busy and self.app.slot() == slot, 'Reopen the selection for the current model.')
                selected = self.panel.selected(key)
                chosen = tuple(numbers[i] for i in box.curselection())
                excerpt = self.content(job, chosen, rows)
                require(self.content(selected, chosen, self.rows(selected)) == excerpt,
                        'The selected lines changed. Reopen the search.')
                value = Selection(key, origin, slot, chosen, excerpt)
                if pin:
                    self.working.pin(value)
                else:
                    self.stage(value)
            except (ValueError, OSError, RuntimeError) as exc:
                status.set(str(exc))
                return
            win.destroy()
            self.panel.saved_results.close()
            self.app.show_page('Command')
            self.app.prompt.focus_set()

        actions = ttk.Frame(frame)
        actions.grid(row=4, column=0, sticky='e')
        self.pin_button = ttk.Button(actions, text='Pin to working set', command=lambda:attach(pin=True), state='disabled')
        self.pin_button.pack(side='left', padx=4)
        self.use_button = button = ttk.Button(actions, text='Use in reply', command=attach, state='disabled')
        button.pack(side='left')

        def changed(_):
            count = len(box.curselection())
            status.set(f'{count} ' + ('line selected' if count == 1 else 'lines selected'))
            button.configure(state='normal' if count else 'disabled')
            self.pin_button.configure(state='normal' if count else 'disabled')

        box.bind('<<ListboxSelect>>', changed)
        box.focus_set()

    def packet(self, value, question):
        require(question.strip(), 'Type a question about the selected matches.')
        require(not question.startswith('[JARVIS network evidence '),
                'Clear the previous report draft before using selected lines.')
        text = f'{reports.MARKER}{value.job_id} {value.slot}]\n{value.excerpt}{reports.QUESTION}{question}'
        limit = question_bytes_limit(self.app.store.session(self.app.session)['mode'], value.slot)
        require(len(text.encode('utf-8')) <= limit, 'Choose fewer lines or shorten the question to fit this model.')
        return text

    def question(self, asked):
        value = self.selection
        if value.project_hit is not None:
            self.app.project_search.validate_attachment(value)
            return self.packet(value, asked)
        (search.check_scope if value.numbers else check_report_scope)(self.app, value.origin)
        require(self.app.slot() == value.slot, 'Choose the result again for the current model.')
        job = self.panel.selected(value.job_id)
        if not value.numbers:
            require(self.report_selection(job) == value, 'The saved report changed. Choose Use in reply again.')
            return self.packet(value, asked)
        require(job['capability'] == search.CAPABILITY and self.content(job, value.numbers, self.rows(job)) == value.excerpt,
                'The saved selection changed. Choose the lines again.')
        return self.packet(value, asked)
