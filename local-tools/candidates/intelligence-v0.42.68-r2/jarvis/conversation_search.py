"""Owner-selected local file search, using the daily Workbench job and Conversation."""
import re
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from .knowledge import EXTENSIONS, read_public
from .project_policy import Policies
from .state import require
from .state_paths import VerifiedFile
from .windows_search import search_file, validate_literal

LABEL = 'Find text in a file'
CAPABILITY = 'windows.search'
SEARCH_TYPES = EXTENSIONS | {'.log'}


def named_search(text):
    """Unambiguous owner commands. Windows paths are taken literally, without shell parsing."""
    text = text.strip().translate(str.maketrans({'“':'"', '”':'"'}))
    quoted = r'"([^"\r\n]+)"'
    match = re.fullmatch(r'(?:find|find text|search for)\s+' + quoted + r'\s+in(?:\s+file)?\s+' + quoted,
                         text, re.I)
    if match:
        return match[2], match[1]
    match = re.fullmatch(r'search(?:\s+file)?\s+' + quoted + r'\s+for\s+' + quoted, text, re.I)
    return (match[1], match[2]) if match else None


def binding(app):
    return app.session, app.selected_project, app.projects.bound(app.session)


def check_scope(app, origin):
    require(binding(app) == origin, 'Conversation or project changed. Reopen File search.')
    check_origin(app, origin)


def check_origin(app, origin):
    app.activation.check_file_search()
    session, selected, bound = origin
    require(app.projects.bound(session) == bound, 'The conversation’s project binding changed.')
    require(app.store.session(session)['mode'] == 'public', 'Choose a public conversation for file search.')
    for project in {selected, bound} - {None}:
        Policies(app.store).admit(project, 'search_excerpts')


class SearchPanel(ttk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, padding=10)
        self.app = app
        self.origin = None
        self.reviewed = None
        self.repeat_from = None
        self.path = tk.StringVar(self)
        self.term = tk.StringVar(self)
        self.notice = tk.StringVar(self)
        self.columnconfigure(0, weight=1)
        self.path_label = ttk.Label(self, text='Public UTF-8 file (up to 512 KiB)', wraplength=640)
        self.path_label.grid(row=0, column=0, columnspan=2, sticky='w')
        self.path_entry = ttk.Entry(self, textvariable=self.path)
        self.path_entry.grid(row=1, column=0, sticky='ew')
        ttk.Button(self, text='Browse…', command=self.choose).grid(row=1, column=1, padx=5)
        ttk.Label(self, text='Text to find (case-sensitive)').grid(row=2, column=0, sticky='w', pady=(8,0))
        self.literal_entry = ttk.Entry(self, textvariable=self.term)
        self.literal_entry.grid(row=3, column=0, columnspan=2, sticky='ew')
        buttons = ttk.Frame(self)
        buttons.grid(row=4, column=0, columnspan=2, sticky='w', pady=8)
        self.run_button = ttk.Button(buttons, text='Search file', command=self.run)
        self.run_button.pack(side='left')
        self.cancel_button = ttk.Button(buttons, text='Cancel search', state='disabled')
        self.cancel_button.pack(side='left', padx=5)
        self.result_button = ttk.Button(buttons, text='View last search result', command=self.show_result)
        self.result_button.pack(side='left', padx=(0,5))
        ttk.Button(buttons, text='Back to Conversation', command=lambda:app.show_page('Command')).pack(side='left')
        ttk.Label(self, textvariable=self.notice, wraplength=600, justify='left').grid(
            row=5, column=0, columnspan=2, sticky='w')
        self.literal_entry.bind('<Return>', lambda _: (self.run(), 'break')[1])
        self.sync()

    def sync(self):
        origin = binding(self.app)
        if origin != self.origin:
            self.origin, self.reviewed = origin, None
            self.clear_repeat()
            self.path.set('')
            self.term.set('')
            self.notice.set('Enter a path or browse. Matching lines are saved in this conversation.')
        panel = self.app.network_tab
        job = panel.active
        owns_job = job and job['capability'] == CAPABILITY and job['session'] == origin[0] and (
            job['inputs']['project'] == (origin[1] or origin[2]))
        self.run_button.configure(state='disabled' if panel.running else 'normal')
        self.cancel_button.configure(state='normal' if owns_job and not panel.cancel.is_set() else 'disabled',
            command=(lambda key=job['id']: panel.stop_search(key)) if owns_job else '')

    def show_result(self):
        job = next((item for item in self.app.network_tab.history()
                    if item['capability'] == CAPABILITY and item['state'] == 'complete'), None)
        if job:
            self.app.network_tab.full(job['id'])
        else:
            self.notice.set('No completed file search in this conversation and project.')

    def stage(self, literal=None):
        self.sync()
        check_scope(self.app, self.origin)
        self.clear_repeat()
        if literal is not None:
            validate_literal(literal)
            self.term.set(literal)
        self.app.open_work_tab(self)
        self.literal_entry.focus_set()
        return 'File search is ready for review. Enter a public file path or browse, then choose Search file.'

    def clear_repeat(self):
        self.repeat_from = None
        self.workflow = None
        self.path_label.configure(text='Public UTF-8 file (up to 512 KiB)')
        self.literal_entry.configure(state='normal')
        self.run_button.configure(text='Search file')

    def stage_repeat(self, job, workflow=None):
        self.sync()
        check_scope(self.app, self.origin)
        require(job['capability'] == CAPABILITY, 'Choose a saved file search.')
        literal = job['inputs']['literal']
        validate_literal(literal)
        self.repeat_from = job['id']
        self.workflow = workflow
        self.term.set(literal)
        self.literal_entry.configure(state='readonly')
        self.reviewed = None
        self.path.set('')
        self.path_label.configure(text='Choose a different public UTF-8 file (up to 512 KiB). Previous file: '
                                  + Path(job['inputs']['file']).name)
        self.run_button.configure(text='Search new file')
        self.notice.set('The new matches will be saved in this conversation.')
        if workflow is not None:
            chat = self.app.store.session(self.origin[0])['title']
            self.run_button.configure(text='Run Search → Compare → Pin')
            self.path_label.configure(text='Choose another public UTF-8 file (up to 512 KiB). Compare with '
                                      + job['inputs']['file'] + ' and pin the comparison in ' + chat + '.')
            self.notice.set('The workflow keeps the original case-sensitive search text shown above.')
        self.app.open_work_tab(self)
        self.path_entry.focus_set()

    def choose(self):
        self.sync()
        origin = self.origin
        try:
            check_scope(self.app, origin)
            name = filedialog.askopenfilename(parent=self.app.root, title='Choose a public text file',
                filetypes=[('UTF-8 text and logs', ' '.join('*'+e for e in sorted(SEARCH_TYPES)))])
            if not name:
                return
            check_scope(self.app, origin)
            self.reviewed = read_public(name, extensions=SEARCH_TYPES)
            self.path.set(str(self.reviewed.path))
            self.notice.set(f'{self.reviewed.metadata[2]:,} bytes · SHA-256 {self.reviewed.digest}')
        except (ValueError, OSError, RuntimeError) as exc:
            self.notice.set(str(exc))

    def run(self):
        try:
            check_scope(self.app, self.origin)
            expected = self.reviewed if self.reviewed and str(self.reviewed.path) == self.path.get() else None
            started = self.app.network_tab.start(LABEL, self.term.get(), path=self.path.get(),
                                                 reviewed=expected, repeat_from=self.repeat_from, workflow=self.workflow)
            if started and self.repeat_from:
                if self.workflow:
                    self.path.set('')
                    self.reviewed = None
                self.clear_repeat()
            return started
        except (ValueError, OSError, RuntimeError) as exc:
            self.notice.set(str(exc))
            return False


def numbered_matches(source, literal, directory, cancel):
    _, files = search_file(source, literal, directory, cancel)
    with VerifiedFile(directory/'search/matching-lines.txt') as result:
        lines = result.stream.read().decode('utf-8').removesuffix('\n')
        result.check()
    return lines, files
