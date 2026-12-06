"""Desktop controls for exchanging portable skills with an external author."""
from __future__ import annotations

import os
import json
import re
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
import tkinter as tk
from tkinter import filedialog, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

from . import skill_exchange as exchange


PAGE_CHARS = 3200
RECEIPT_CHARS = 1700
ANY_REQUEST = 'Any verified return or standalone set'
_REFERENCE = r'([a-fA-F0-9]{8,64})/([^\s/]+)'


def sections(text):
    """Partition a Markdown document at headings without dropping any source text."""
    found = []
    start = position = 0
    heading = 'Opening'
    fence = ''
    for line in text.splitlines(keepends=True):
        marker = re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$', line.rstrip('\r\n'))
        if marker:
            token, rest = marker.groups()
            if not fence:
                fence = token
            elif token.startswith(fence) and not rest.strip():
                fence = ''
        elif not fence:
            match = re.match(r'^ {0,3}#{1,6}[ \t]+(.+?)\s*$', line)
            if match:
                if position > start:
                    found.append((heading, start, position))
                heading = re.sub(r'\s+#+\s*$', '', match[1]).strip() or 'Untitled heading'
                start = position
        position += len(line)
    if position > start or not found:
        found.append((heading, start, position))
    return found


def _display(value):
    if isinstance(value, dict):
        return str(value.get('id') or value.get('name') or value.get('label') or value)
    return str(value)


def _display_text(text):
    # Tk uses LF for display indices. The package reader verifies the original bytes.
    return text.replace('\r\n', '\n').replace('\r', '\n')


def _matches(record, skill, query):
    fields = [record['title'], skill['id'], skill.get('title', ''), skill.get('description', '')]
    fields.extend(_display(item) for item in skill.get('tools', []))
    fields.extend(_display(item) for item in skill.get('sources', []))
    haystack = ' '.join(fields).casefold()
    return all(term in haystack for term in query.casefold().split())


def _skill_metadata(record, item):
    ids = {_display(ref) for ref in item.get('sources', [])}
    cited = [source for source in record['sources'] if source['id'] in ids]
    return json.dumps({'skill': item, 'cited_source_records': cited}, ensure_ascii=False, indent=2)


def _paged(text, number, size):
    pages = max(1, (len(text) + size - 1) // size)
    if not 1 <= number <= pages:
        raise ValueError(f'Choose a page from 1 to {pages}.')
    return text[(number - 1) * size:number * size], pages


def _resolve(records, revision, skill_id):
    matches = [record for record in records if record['revision'].startswith(revision.lower())]
    if len(matches) != 1:
        raise ValueError('Supply a unique revision prefix from the Skills library.')
    record = matches[0]
    skill = next((item for item in record['skills'] if item['id'] == skill_id), None)
    if skill is None:
        raise ValueError('The selected revision does not contain this skill ID.')
    return record, skill


def library_command(library_path, text):
    """Return local skill text for a recognised explicit command, else None."""
    query = text.strip()
    find = re.fullmatch(r'find skills?\s+(.+?)(?:\s+page\s+([0-9]+))?', query, re.I)
    sets = re.fullmatch(r'list skill sets(?:\s+page\s+([0-9]+))?', query, re.I)
    index = re.fullmatch(r'list skill sections\s+' + _REFERENCE + r'(?:\s+page\s+([0-9]+))?', query, re.I)
    inspect = re.fullmatch(r'inspect skill\s+' + _REFERENCE + r'(?:\s+page\s+([0-9]+))?', query, re.I)
    read = re.fullmatch(r'read skill\s+' + _REFERENCE + r'(?:\s+section\s+([0-9]+))?(?:\s+page\s+([0-9]+))?', query, re.I)
    if not any((find, sets, index, inspect, read)):
        return None
    records = exchange.list_sets(library_path)
    if find or sets:
        if find:
            lines = [f"{record['revision'][:16]}/{item['id']}  {item.get('title') or item['id']} — {record['title']}"
                     for record in records for item in record['skills'] if _matches(record, item, find[1])]
            page = int(find[2] or 1)
        else:
            lines = [f"{record['revision'][:16]}  {record['title']} ({len(record['skills'])} skills)"
                     for record in records]
            page = int(sets[1] or 1)
        if not lines:
            return 'No matching imported skills.' if find else 'No skill sets have been imported.'
        result, pages = _paged('\n'.join(lines), page, RECEIPT_CHARS)
        return f'Library results · page {page}/{pages}\n{result}'
    match = index or inspect or read
    record, skill = _resolve(records, match[1], match[2])
    if inspect:
        page = int(inspect[3] or 1)
        result, pages = _paged(_skill_metadata(record, skill), page, RECEIPT_CHARS)
        return f"{skill['id']} functions and sources · page {page}/{pages}\n{result}"
    body = _display_text(exchange.read_skill(library_path, record['revision'], skill['id']))
    document = sections(body)
    if index:
        page = int(index[3] or 1)
        result, pages = _paged('\n'.join(f'{i}. {name}' for i, (name, _, _) in enumerate(document, 1)),
                               page, RECEIPT_CHARS)
        return f"Sections of {skill['id']} · page {page}/{pages}\n{result}"
    number, page = int(read[3] or 1), int(read[4] or 1)
    if not 1 <= number <= len(document):
        raise ValueError(f'Choose a section from 1 to {len(document)}.')
    name, begin, end = document[number - 1]
    result, pages = _paged(body[begin:end], page, RECEIPT_CHARS)
    return f"{skill['id']} · section {number}/{len(document)} · {name} · page {page}/{pages}\n{result}"


def _work(outbox, operation, args, kwargs):
    """Detached file I/O. The worker owns no widget, Tk variable or Store handle."""
    try:
        outbox.put((True, operation(*args, **kwargs)))
    except Exception as exc:
        outbox.put((False, str(exc) or type(exc).__name__))


class ExchangeStudio:
    """Mount the external authoring workflow and portable library inside a frame."""

    def __init__(self, parent, app, library_path):
        self.app = app
        self.library = Path(library_path)
        self.host = ttk.Frame(parent, padding=6)
        self.host.pack(fill='both', expand=True)
        self.tabs = ttk.Notebook(self.host)
        self.tabs.pack(fill='both', expand=True)
        self.author = ttk.Frame(self.tabs, padding=5)
        self.browse = ttk.Frame(self.tabs, padding=5)
        self.tabs.add(self.author, text='Prepare for GPT or another author')
        self.tabs.add(self.browse, text='Imported skills')
        self.sources = []
        self.records = []
        self.matches = []
        self.body = ''
        self.current = None
        self.current_data = None
        self.current_record = None
        self.request_path = None
        self.need_title = None
        self.need_session = None
        self.pending = None
        self.poll_id = None
        self.closed = False
        self.status = tk.StringVar(self.host)
        self._author_controls()
        self._library_controls()
        ttk.Label(self.host, textvariable=self.status, wraplength=720).pack(fill='x', pady=(5, 0))
        self.host.bind('<Destroy>', self._destroy, add='+')
        self.refresh()

    def _author_controls(self):
        frame = self.author
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(4, weight=1)
        ttk.Label(frame, text='What skill set should the external author create?').grid(row=0, sticky='w')
        self.title = tk.StringVar(frame)
        ttk.Entry(frame, textvariable=self.title).grid(row=1, sticky='ew', pady=(1, 5))
        ttk.Label(frame, text='Research objective, expected output, and examples').grid(row=2, sticky='w')
        self.brief = ScrolledText(frame, height=3, wrap='word')
        self.brief.grid(row=3, sticky='ew')
        area = ttk.LabelFrame(frame, text='Sources to include', padding=4)
        area.grid(row=4, sticky='nsew', pady=5)
        area.columnconfigure(0, weight=1)
        area.rowconfigure(0, weight=1)
        self.source_list = tk.Listbox(area, height=3, selectmode='extended', exportselection=False)
        self.source_list.grid(row=0, column=0, sticky='nsew')
        scroll = ttk.Scrollbar(area, command=self.source_list.yview)
        scroll.grid(row=0, column=1, sticky='ns')
        self.source_list.configure(yscrollcommand=scroll.set)
        actions = ttk.Frame(area)
        actions.grid(row=1, sticky='ew')
        for label, command in [('Add files', self._files), ('Add folder', self._folder),
                               ('Add URL', self._url), ('Label and locator', self._source_details),
                               ('Remove selected', self._remove)]:
            ttk.Button(actions, text=label, command=command).pack(side='left', padx=2)
        buttons = ttk.Frame(frame)
        buttons.grid(row=5, sticky='w')
        ttk.Button(buttons, text='Create authoring folder', command=lambda: self._prepare(False)).pack(side='left')
        ttk.Button(buttons, text='Create authoring ZIP', command=lambda: self._prepare(True)).pack(side='left', padx=4)
        self.show_output = ttk.Button(buttons, text='Open output folder', command=self._open_output, state='disabled')
        self.show_output.pack(side='left')
        ttk.Button(buttons, text='New brief', command=self._new_brief).pack(side='left', padx=4)
        ttk.Label(frame, text='Take the prepared packet to your GPT account or another author. '
                  'Bring its returned folder or ZIP to Imported skills.', wraplength=710).grid(row=6, sticky='w', pady=5)

    def _library_controls(self):
        frame = self.browse
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(2, weight=1)
        top = ttk.Frame(frame)
        top.grid(row=0, sticky='ew')
        ttk.Button(top, text='Import returned folder', command=lambda: self._import(False)).pack(side='left')
        ttk.Button(top, text='Import returned ZIP', command=lambda: self._import(True)).pack(side='left', padx=3)
        ttk.Button(top, text='Refresh library', command=self.refresh).pack(side='left')
        self.request_choice = tk.StringVar(frame, value=ANY_REQUEST)
        self.requests = ttk.Combobox(top, textvariable=self.request_choice, state='readonly', width=30,
                                     values=[ANY_REQUEST])
        self.requests.pack(side='left', padx=4)
        search = ttk.Frame(frame)
        search.grid(row=1, sticky='ew', pady=3)
        ttk.Label(search, text='Find a skill').pack(side='left')
        self.filter = tk.StringVar(frame)
        ttk.Entry(search, textvariable=self.filter).pack(side='left', fill='x', expand=True, padx=5)
        self.filter.trace_add('write', lambda *_: self._list())
        split = ttk.Panedwindow(frame, orient='horizontal')
        split.grid(row=2, sticky='nsew')
        left, right = ttk.Frame(split), ttk.Frame(split, padding=(4, 0, 0, 0))
        split.add(left, weight=1)
        split.add(right, weight=3)
        self.tree = ttk.Treeview(left, show='tree', selectmode='browse', height=7)
        self.tree.heading('#0', text='Skill sets and procedures')
        tree_scroll = ttk.Scrollbar(left, command=self.tree.yview)
        tree_scroll.pack(side='right', fill='y')
        self.tree.configure(yscrollcommand=tree_scroll.set)
        self.tree.pack(fill='both', expand=True)
        self.tree.bind('<<TreeviewSelect>>', self._select)
        self.details = tk.StringVar(right, value='Select an imported set or skill.')
        ttk.Label(right, textvariable=self.details, wraplength=500).pack(fill='x')
        modes = ttk.Frame(right)
        modes.pack(fill='x')
        self.procedure_button = ttk.Button(modes, text='Full procedure', command=self._procedure)
        self.procedure_button.pack(side='left')
        self.metadata_button = ttk.Button(modes, text='Functions and sources', command=self._metadata)
        self.metadata_button.pack(side='left', padx=3)
        self.files_button = ttk.Button(modes, text='Package files…', command=self._inspect_files)
        self.files_button.pack(side='left')
        self.pages = tk.StringVar(right)
        self.reader = ScrolledText(right, height=8, width=35, wrap='word', state='disabled', exportselection=False)
        self.reader.pack(fill='both', expand=True)
        controls = ttk.Frame(right)
        controls.pack(fill='x')
        self.prev = ttk.Button(controls, text='Previous page', command=lambda: self._page(self.page - 1))
        self.prev.pack(side='left')
        self.next = ttk.Button(controls, text='Next page', command=lambda: self._page(self.page + 1))
        self.next.pack(side='left', padx=2)
        ttk.Label(controls, textvariable=self.pages).pack(side='left', padx=4)
        self.append = ttk.Button(right, text='Add selected passage to unsent draft', command=self._append)
        self.append.pack(anchor='w', pady=2)
        tool_row = ttk.Frame(right)
        tool_row.pack(fill='x')
        self.tool = tk.StringVar(tool_row)
        self.tools = ttk.Combobox(tool_row, textvariable=self.tool, state='readonly', width=21)
        self.tools.pack(side='left')
        self.review_tool = ttk.Button(tool_row, text='Review Workbench tool', command=self._review_tool)
        self.review_tool.pack(side='left', padx=3)
        self._reader('', None)

    def _guard(self):
        if self.pending:
            self.status.set('The current file operation is still running. Its result will appear here.')
            return False
        return True

    @property
    def busy(self):
        """Keep the application's Store and event loop alive until linkage completes."""
        return self.pending is not None

    def prefill_need(self, objective):
        """Begin an external research brief without replacing an owner's unfinished form."""
        self.tabs.select(self.author)
        objective = str(objective).strip()
        if not objective or not self._guard():
            return False
        if self.title.get().strip() or self.brief.get('1.0', 'end-1c').strip() or self.sources:
            self.status.set('Your current brief is still here. Finish it or start a new brief, then open the saved need.')
            return False
        self.need_title = objective.splitlines()[0][:120]
        self.need_session = self.app.session
        self.title.set(self.need_title)
        self.brief.insert('1.0', objective + '\n\n'
            'Gather primary sources, applicable editions and one worked example. Mark unavailable evidence.\n'
            'Identify when each skill applies, its exceptions, and the evidence supporting its decisions.\n'
            'Specify inputs, functions or tools, and the expected output. Include a known-good example '
            'that the owner can use to check the result.')
        self.status.set('Research objective added. Attach relevant sources and choose a packet format.')
        return True

    def _add(self, values):
        for value in values:
            if value and not any(value == self._source_location(item) for item in self.sources):
                self.sources.append(value)
                self.source_list.insert('end', value)

    @staticmethod
    def _source_location(item):
        if isinstance(item, dict):
            return item.get('path') or item.get('url')
        return item

    def _source_details(self):
        if not self._guard():
            return
        picked = self.source_list.curselection()
        if len(picked) != 1:
            self.status.set('Select one source to edit its label and page, section, or time locator.')
            return
        i = picked[0]
        source = self.sources[i]
        location = self._source_location(source)
        values = source if isinstance(source, dict) else {}
        title = simpledialog.askstring('Source label', 'Title or edition (optional)',
                                       initialvalue=values.get('label', ''), parent=self.host)
        if title is None:
            return
        locator = simpledialog.askstring('Source location', 'Clause, chapter, page range or timecode (optional)',
                                         initialvalue=values.get('locator', ''), parent=self.host)
        if locator is None:
            return
        key = 'url' if location.lower().startswith(('http://', 'https://')) else 'path'
        self.sources[i] = {key: location, 'label': title.strip(), 'locator': locator.strip()}
        self.source_list.delete(i)
        self.source_list.insert(i, ' · '.join(value for value in (title.strip(), locator.strip(), location) if value))
        self.source_list.selection_set(i)

    def _files(self):
        if self._guard():
            self._add(filedialog.askopenfilenames(parent=self.host, title='Choose sources for the external author'))

    def _folder(self):
        if self._guard():
            self._add([filedialog.askdirectory(parent=self.host, title='Choose a source folder')])

    def _url(self):
        if self._guard():
            value = simpledialog.askstring('Source URL', 'Enter a public HTTP or HTTPS source URL.', parent=self.host)
            if value:
                self._add([value.strip()])

    def _remove(self):
        if self._guard():
            for i in reversed(self.source_list.curselection()):
                del self.sources[i]
                self.source_list.delete(i)

    def _new_brief(self):
        from tkinter import messagebox
        if not self._guard():
            return
        if self.title.get() or self.brief.get('1.0', 'end-1c') or self.sources:
            if not messagebox.askyesno('New authoring brief', 'Clear the current source selection, title and brief?',
                                       parent=self.host, default='no'):
                return
        self.title.set('')
        self.brief.delete('1.0', 'end')
        self.sources.clear()
        self.source_list.delete(0, 'end')
        self.need_title = self.need_session = None
        self.app.active_skill_need = None
        self.status.set('Ready for a new authoring brief.')

    def _prepare(self, archive):
        if not self._guard():
            return
        title = self.title.get().strip()
        if not title:
            self.status.set('Give the skill set a title before preparing it.')
            return
        if archive:
            path = filedialog.asksaveasfilename(parent=self.host, title='Create a new authoring ZIP',
                        defaultextension='.zip', filetypes=[('ZIP archive', '*.zip')])
        else:
            path = filedialog.askdirectory(parent=self.host, title='Choose or create an empty output folder')
        if path:
            need = getattr(self.app, 'active_skill_need', None)
            if self.need_title != title or self.need_session != self.app.session:
                need = None
            self._start('prepare', exchange.prepare_packet,
                        (path, title, list(self.sources), self.library),
                        {'brief': self.brief.get('1.0', 'end-1c')}, need)

    def _open_output(self):
        try:
            if self.request_path is None:
                return
            folder = self.request_path if self.request_path.is_dir() else self.request_path.parent
            if not folder.is_dir():
                raise ValueError('The created folder is missing.')
            os.startfile(str(folder))
        except (OSError, ValueError, AttributeError) as exc:
            self.status.set(str(exc))

    def _import(self, archive):
        if not self._guard():
            return
        if archive:
            path = filedialog.askopenfilename(parent=self.host, title='Choose the returned skill set',
                                               filetypes=[('ZIP archive', '*.zip')])
        else:
            path = filedialog.askdirectory(parent=self.host, title='Choose the returned skill set')
        if path:
            selected = self.request_choice.get()
            options = {} if selected == ANY_REQUEST else {'expected_request_id': selected.split(' · ')[-1]}
            self._start('import', exchange.import_set, (path, self.library), options)

    def _start(self, kind, op, args, kwargs, need=None, subject=None):
        outbox = Queue()
        thread = Thread(target=_work, args=(outbox, op, args, kwargs), name='jarvis-skill-exchange', daemon=False)
        self.pending = (kind, outbox, need, subject)
        try:
            thread.start()
        except RuntimeError as exc:
            self.pending = None
            self.status.set(str(exc))
            return
        self.status.set({'prepare':'Preparing source packet…', 'import':'Checking and preserving the returned set…',
                         'asset':'Verifying package file…'}[kind])
        self.poll_id = self.host.after(100, self._poll)

    def _poll(self):
        self.poll_id = None
        if self.closed or not self.pending:
            return
        kind, outbox, need, subject = self.pending
        try:
            ok, result = outbox.get_nowait()
        except Empty:
            self.poll_id = self.host.after(100, self._poll)
            return
        self.pending = None
        if not ok:
            self.status.set(result)
        elif kind == 'asset':
            revision, member = subject
            if self.current_record and self.current_record['revision'] == revision:
                self.details.set(member + ' · verified text')
                self._reader(result, None)
                self.status.set('Viewing a read-only file from the imported set.')
            else:
                self.status.set('A different set was selected while the package file was being read.')
        elif kind == 'prepare':
            self.request_path = Path(result['path'])
            self.show_output.configure(state='normal')
            message = (f"Created {self.request_path} with {result['source_count']} sources. "
                       "Open AUTHORING.md in your external authoring chat.")
            try:
                if need:
                    self.app.skills_packet_prepared(result['request_id'], need)
            except Exception as exc:
                message += f' The packet was saved, but the need link could not be recorded. {exc}'
            try:
                self._refresh_requests()
            except Exception as exc:
                message += f' The request list could not refresh. {exc}'
            self.status.set(message)
        else:
            self.filter.set('')
            self.refresh(select=result['revision'])
            message = f"Imported {result['title']} · {len(result['skills'])} skills · {result['source_count']} sources."
            try:
                self.app.skills_set_imported(result.get('request_id'), result['revision'])
            except Exception as exc:
                message += f' The set was saved, but the need link could not be recorded. {exc}'
            self.status.set(message)

    def _destroy(self, event):
        if event.widget is not self.host:
            return
        self.closed = True
        if self.poll_id is not None:
            self.host.after_cancel(self.poll_id)
            self.poll_id = None
        # Any in-flight atomic filesystem operation finishes in its owning worker.
        # The non-daemon thread needs neither Tk nor the app and cannot update a new window.

    def refresh(self, select=None):
        if not self._guard():
            return
        try:
            self.records = exchange.list_sets(self.library)
            self._refresh_requests()
        except Exception as exc:
            self.records = []
            self._list()
            self.status.set('Could not read the skills library. ' + str(exc))
            return
        self._list(select)
        self.status.set(f'{len(self.records)} imported skill sets.')

    def _refresh_requests(self):
        values = [ANY_REQUEST, *(f"{r['title']} · {r['request_id']}" for r in exchange.list_requests(self.library))]
        self.requests.configure(values=values)
        if self.request_choice.get() not in values:
            self.request_choice.set(ANY_REQUEST)

    def _list(self, select=None):
        self.tree.delete(*self.tree.get_children())
        self.matches = {}
        self.current_data = None
        self.current_record = None
        self.files_button.configure(state='disabled')
        self.procedure_button.configure(state='disabled')
        self.metadata_button.configure(state='disabled')
        self._tool_choices([])
        self._reader('', None)
        self.details.set('Select an imported set or skill.')
        for ri, record in enumerate(self.records):
            matches = [item for item in record['skills'] if _matches(record, item, self.filter.get())]
            if not matches:
                continue
            key = f'r{ri}'
            self.tree.insert('', 'end', iid=key, text=f"{record['title']} · {record['revision'][:12]}", open=True)
            self.matches[key] = (record, None)
            for i, item in enumerate(matches):
                child = f'{key}-{i}'
                self.tree.insert(key, 'end', iid=child, text=item.get('title') or item['id'])
                self.matches[child] = (record, item)
            if record['revision'] == select:
                self.tree.selection_set(key)
                self.tree.see(key)

    def _select(self, _event=None):
        selection = self.tree.selection()
        if not selection or selection[0] not in self.matches:
            return
        record, item = self.matches[selection[0]]
        try:
            self.current_record = record
            self.files_button.configure(state='normal')
            self._tool_choices(item.get('tools', []) if item else [])
            if not item:
                self.current_data = None
                self.procedure_button.configure(state='disabled')
                self.metadata_button.configure(state='disabled')
                self.details.set(f"{record['title']} · {len(record['skills'])} skills · {record['source_count']} sources")
                lines = [f"Revision: {record['revision']}", f"Request: {record.get('request_id') or 'Independent set'}",
                         f"Provenance: {record.get('provenance','')}", '', 'Available skills:']
                lines += [f"• {s['id']} — {s.get('description', '')}" for s in record['skills']]
                lines.extend(['', 'Sources:'])
                for src in record['sources']:
                    lines.append(' · '.join(str(src[k]) for k in ('id','label','locator','url','path') if src.get(k)))
                self._reader('\n'.join(lines), None)
                return
            self.current_data = (record, item)
            self.procedure_button.configure(state='normal')
            self.metadata_button.configure(state='normal')
            self.details.set(f"{item.get('title') or item['id']} · {record['revision'][:12]} · "
                             f"{len(item.get('tools', []))} declared tool(s) · {len(item.get('sources', []))} cited source(s)")
            self._procedure()
        except Exception as exc:
            self._reader('', None)
            self.details.set('Unable to read this skill set.')
            self.status.set(str(exc))

    def _procedure(self):
        if self.current_data:
            record, item = self.current_data
            try:
                body = exchange.read_skill(self.library, record['revision'], item['id'])
                self._reader(body, (record['revision'], item['id']))
            except Exception as exc:
                self._reader('', None)
                self.status.set('Could not verify this procedure. ' + str(exc))

    def _metadata(self):
        if self.current_data:
            record, item = self.current_data
            self._reader(_skill_metadata(record, item), None)

    def _tool_choices(self, declared):
        from .combined_workbench import CAPABILITIES
        known = list(dict.fromkeys(_display(tool) for tool in declared if _display(tool) in CAPABILITIES))
        self.tools.configure(values=known)
        self.tool.set(known[0] if known else '')
        self.review_tool.configure(state='normal' if known else 'disabled')

    def _review_tool(self):
        from .combined_workbench import CAPABILITIES
        selected = self.tool.get()
        if not self.current_data or selected not in CAPABILITIES:
            return
        if selected not in [_display(tool) for tool in self.current_data[1].get('tools', [])]:
            return
        try:
            self.status.set(self.app.combined.stage(selected))
        except Exception as exc:
            self.status.set(str(exc))

    def _inspect_files(self):
        if not self.current_record or not self._guard():
            return
        record = self.current_record
        try:
            members = exchange.list_members(self.library, record['revision'])
        except Exception as exc:
            self.status.set(str(exc))
            return
        window = tk.Toplevel(self.host)
        window.title('Imported package files')
        window.geometry('680x390')
        window.transient(self.host.winfo_toplevel())
        tree = ttk.Treeview(window, columns=('size',), selectmode='browse')
        tree.heading('#0', text='Preserved file')
        tree.heading('size', text='Bytes')
        tree.column('size', width=100, stretch=False)
        bar = ttk.Scrollbar(window, command=tree.yview)
        bar.pack(side='right', fill='y')
        tree.configure(yscrollcommand=bar.set)
        tree.pack(fill='both', expand=True)
        for i, member in enumerate(members):
            tree.insert('', 'end', iid=str(i), text=member['path'], values=[f"{member['bytes']:,}"])
        buttons = ttk.Frame(window)
        buttons.pack(fill='x')

        def view():
            selected = tree.selection()
            if not selected or not self._guard():
                return
            member = members[int(selected[0])]['path']
            window.destroy()
            self._start('asset', exchange.read_text_member, (self.library, record['revision'], member), {},
                        subject=(record['revision'], member))

        def open_folder():
            try:
                # Open only the checked package directory. Files and scripts are never launched.
                current = next(r for r in exchange.list_sets(self.library) if r['revision'] == record['revision'])
                folder = Path(current['path'])
                if not folder.is_dir():
                    raise ValueError('The imported package folder is missing.')
                os.startfile(str(folder))
            except Exception as exc:
                self.status.set(str(exc))

        ttk.Button(buttons, text='View selected as text', command=view).pack(side='left')
        ttk.Button(buttons, text='Open package folder', command=open_folder).pack(side='left', padx=4)
        ttk.Button(buttons, text='Close', command=window.destroy).pack(side='left')

    def _reader(self, text, identity):
        self.body, self.current = _display_text(text), identity
        self._page(1)
        self.append.configure(state='normal' if self.current else 'disabled')

    def _page(self, number):
        text, pages = _paged(self.body, number, PAGE_CHARS)
        self.page = number
        self.reader.configure(state='normal')
        self.reader.delete('1.0', 'end')
        self.reader.insert('1.0', text)
        self.reader.configure(state='disabled')
        self.reader.yview_moveto(0)
        self.pages.set(f'Page {number}/{pages}')
        self.prev.configure(state='normal' if number > 1 else 'disabled')
        self.next.configure(state='normal' if number < pages else 'disabled')

    def _append(self):
        if not self.current:
            return
        try:
            from .skills_runtime import stage_guidance
            if not self.reader.tag_ranges('sel'):
                raise ValueError('Select the exact procedure text you want in the unsent draft.')
            selected = self.reader.get('sel.first', 'sel.last')
            revision, skill_id = self.current
            verified = exchange.read_skill(self.library, revision, skill_id)
            if _display_text(verified) != self.body:
                raise ValueError('The procedure changed. Reopen the skill before selecting a passage.')
            stage_guidance(self.app, f"Skill {skill_id} · revision {revision[:16]}\n{selected}")
            self.status.set('Selected passage added to the unsent Conversation draft.')
        except Exception as exc:
            self.status.set(str(exc))
