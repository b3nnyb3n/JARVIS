"""Keep selected search lines and saved reports available in their originating conversation."""
import json
from pathlib import Path
import re
from tkinter import ttk

from . import conversation_reports as reports, conversation_search as search
from .terminal_capture import check_scope as check_report_scope
from .state import canon, fingerprint, require

REPORT_TYPES = frozenset(reports.FILES) | {'windows.search.compare', 'delegation.result'}

def report_pin_key(origin):
    return 'conversation:report-pins:v1:' + canon(origin)


def report_pin(job):
    title = job['inputs']['report']
    if job['inputs'].get('workflow_file'):
        title += ' · ' + job['inputs']['workflow_file']
    label = title + ' · ' + job['started'][:19].replace('T', ' ') + ' UTC'
    return dict(job=job['id'], name=label, capability=job['capability'], digest=job['outcome_hash'])


def add_pin(db, key, item):
    row = db.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
    items = json.loads(row[0]) if row else []
    if item not in items:
        db.execute('INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)', (key, canon(items + [item])))


class WorkingSet:
    def __init__(self, match):
        self.match = match
        self.app = match.app
        self.origin = None
        self.items = []
        self.bar = ttk.Frame(self.app.prompt.master)
        ttk.Label(self.bar, text='Working set').pack(side='left', padx=(0, 4))
        self.choice = ttk.Combobox(self.bar, state='readonly', width=20)
        self.choice.pack(side='left', fill='x', expand=True)
        self.open_button = ttk.Button(self.bar, text='Open result', command=self.open_result)
        self.open_button.pack(side='left', padx=4)
        self.use_button = ttk.Button(self.bar, text='Use in reply', command=self.use)
        self.use_button.pack(side='left', padx=4)
        self.unpin_button = ttk.Button(self.bar, text='Unpin', command=self.unpin)
        self.unpin_button.pack(side='left')

    def key(self, origin, report=False):
        return report_pin_key(origin) if report else 'conversation:working-set:v1:' + canon(origin)

    def read(self, origin, report=False):
        row = self.app.store.db.execute('SELECT value FROM settings WHERE key=?', (self.key(origin, report),)).fetchone()
        return json.loads(row[0]) if row else []

    def sync(self):
        origin = search.binding(self.app)
        items = self.read(origin)
        if items:
            try:
                search.check_scope(self.app, origin)
            except (OSError, RuntimeError, ValueError):
                items = []
        report_pins = self.read(origin, report=True)
        if report_pins:
            try:
                check_report_scope(self.app, origin)
                allowed = self.app.activation.permit.get('conversation_windows_reports', [])
                items.extend(p for p in report_pins if p['capability'] in allowed or
                             (p['capability'] == 'delegation.result' and self.app.activation.permit.get('delegation_manual_v1')) or
                             (p['capability'] == 'windows.search.compare' and self.app.activation.permit.get('conversation_file_search')))
            except (OSError, RuntimeError, ValueError):
                pass
        if self.origin == origin and self.items == items:
            return
        previous = self.choice.current()
        keep = self.items[previous] if self.origin == origin and 0 <= previous < len(self.items) else None
        self.origin, self.items = origin, items
        labels = [p['name'] if 'capability' in p else f"{p['name']} · lines " + ', '.join(map(str, p['lines']))
                  for p in items]
        self.choice.configure(values=[s if labels.count(s) == 1 else f"{s} · {p['job'][:12]}"
                                      for s, p in zip(labels, items)])
        self.choice.set('')
        if items:
            if keep in items or len(items) == 1:
                self.choice.current(items.index(keep) if keep in items else 0)
            self.bar.pack(fill='x', before=self.app.prompt, pady=(3, 0))
        else:
            self.bar.pack_forget()

    def pin(self, value):
        search.check_scope(self.app, value.origin)
        job = self.match.panel.selected(value.job_id)
        excerpt = self.match.content(job, value.numbers, self.match.rows(job))
        require(job['capability'] == search.CAPABILITY and excerpt == value.excerpt,
                'The saved matches changed. Select them again.')
        item = dict(job=value.job_id, lines=list(value.numbers), name=Path(job['inputs']['file']).name,
                    digest=fingerprint(excerpt))
        self.save_item(value.origin, item)

    def pin_report(self, key):
        origin = search.binding(self.app)
        check_report_scope(self.app, origin)
        job = self.match.panel.selected(key)
        self.match.report_selection(job)
        self.save_item(origin, report_pin(job))

    def save_item(self, origin, item):
        report = 'capability' in item
        with self.app.store.tx():
            add_pin(self.app.store.db, self.key(origin, report), item)
        self.sync()
        self.choice.current(self.items.index(item))
        self.app.status.set('Pinned to this conversation.')

    def chosen(self):
        require(search.binding(self.app) == self.origin, 'Conversation or project changed. Reopen the working set.')
        index = self.choice.current()
        require(0 <= index < len(self.items), 'Choose a pinned selection in the working set.')
        item = self.items[index]
        report = 'capability' in item
        (check_report_scope if report else search.check_scope)(self.app, self.origin)
        require(item in self.read(self.origin, report), 'This selection was unpinned.')
        return item

    def resolve(self):
        item = self.chosen()
        job = self.match.panel.selected(item['job'])
        if 'capability' in item:
            require(job['capability'] == item['capability'] and job['outcome_hash'] == item['digest'],
                    'The pinned report changed. Review the saved result again.')
            return self.match.report_selection(job)
        require(job['capability'] == search.CAPABILITY, 'The pinned search is unavailable.')
        value = self.match.selection_for(job, tuple(item['lines']))
        require(fingerprint(value.excerpt) == item['digest'], 'The saved matches changed. Review the result again.')
        return value

    def use(self):
        try:
            require(not self.app.busy, 'Finish the current request first.')
            self.match.stage(self.resolve())
        except (OSError, RuntimeError, ValueError) as exc:
            self.app.status.set(str(exc))

    def open_result(self):
        try:
            key = self.resolve().job_id
            if self.chosen().get('capability') == 'delegation.result':
                self.app.returned_inbox.open_delivery(key)
            else:
                self.match.panel.full(key)
        except (OSError, RuntimeError, ValueError) as exc:
            self.app.status.set(str(exc))

    def unpin(self):
        try:
            item = self.chosen()
            report = 'capability' in item
            key = self.key(self.origin, report)
            with self.app.store.tx():
                items = self.read(self.origin, report)
                items.remove(item)
                if items:
                    self.app.store.db.execute('UPDATE settings SET value=? WHERE key=?', (canon(items), key))
                else:
                    self.app.store.db.execute('DELETE FROM settings WHERE key=?', (key,))
            staged = self.match.selection
            if staged and (staged.job_id, list(staged.numbers)) == (item['job'], item.get('lines', [])):
                self.match.clear()
            self.sync()
            self.app.status.set('Unpinned. The saved result is still in this chat.')
        except (OSError, RuntimeError, ValueError) as exc:
            self.app.status.set(str(exc))

    def referenced(self, question):
        if not re.match(r'^(?:(?:please|jarvis)[, ]+)*(?:what|which|why|when|where|who|how|is|are|do|did|does|'
                        r'can|could|compare|explain|describe|summari[sz]e|tell|identify|using|from|based on)\b',
                        question, re.I):
            return False
        return bool(re.search(r'\bpinned (?:file.search )?(?:matches|lines|readings|results?|selections?|items?|'
                              r'comparisons?|reports?|reviews?|repl(?:y|ies)|terminal output)\b', question, re.I))

    def question(self, asked, staged):
        require(self.items, 'Choose a saved result and pin it to this conversation first.')
        item = self.chosen()
        for description, capability in [('comparison', 'windows.search.compare'), ('terminal output', reports.TERMINAL),
                                        ('review', 'delegation.result')]:
            if re.search(r'\bpinned ' + description + r's?\b', asked, re.I):
                require(item.get('capability') == capability, 'Select the intended '+description+' in the working set.')
        if re.search(r'\bpinned repl(?:y|ies)\b', asked, re.I):
            require(item.get('capability') == 'delegation.result', 'Select the intended review in the working set.')
        if re.search(r'\bpinned (?:file.search )?(?:matches|lines|readings)\b', asked, re.I):
            require('lines' in item, 'Select the intended file-search lines in the working set.')
        value = self.resolve()
        if staged is not None:
            require(staged == value, 'The attachment and selected pin differ. Choose Use in reply on the intended pin.')
        require(staged is not None or self.app.slot() in reports.LOCAL_CHAT,
                'Choose Use in reply to review the pin for this model.')
        return self.match.packet(value, asked)
