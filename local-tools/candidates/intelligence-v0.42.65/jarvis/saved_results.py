"""Browse this chat's saved Windows, network and file-search results without rerunning them."""
import tkinter as tk
from pathlib import Path
from tkinter import ttk
from .search_comparison import ordered_pair
from . import search_workflow


class SavedResults:
    page_size = 24

    def __init__(self, panel):
        self.panel = panel
        self.window = None
        self.offset = 0
        self.jobs = {}

    def open(self):
        self.panel.sync()
        if self.window is not None:
            self.refresh_if_open()
            self.window.lift()
            self.tree.focus_set()
            return
        parent = self.panel.app.root
        self.window = win = tk.Toplevel(parent)
        chat = self.panel.app.store.session(self.panel.app.session)['title']
        win.title('Saved results | '+chat)
        win.transient(parent)
        win.geometry('720x435')
        win.protocol('WM_DELETE_WINDOW', self.close)
        win.bind('<Escape>', lambda _: self.close())
        frame = ttk.Frame(win, padding=10)
        frame.pack(fill='both', expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(1, weight=1)
        ttk.Label(frame, text='Ctrl-click an original file search and its rerun, then choose Compare.').grid(
            row=0, column=0, sticky='w', pady=(0,5))
        self.tree = tree = ttk.Treeview(frame, columns=('report', 'time', 'state'), show='headings',
                                        selectmode='extended', height=9)
        for name, label, width in (('report','Result',295), ('time','Time (UTC)',165), ('state','Status',85)):
            tree.heading(name, text=label)
            tree.column(name, width=width, minwidth=65, stretch=name=='report')
        tree.grid(row=1, column=0, sticky='nsew')
        scroll = ttk.Scrollbar(frame, orient='vertical', command=tree.yview)
        scroll.grid(row=1, column=1, sticky='ns')
        tree.configure(yscrollcommand=scroll.set)
        self.notice = tk.StringVar(win)
        ttk.Label(frame, textvariable=self.notice, wraplength=610).grid(row=2, column=0, sticky='w', pady=5)
        bar = ttk.Frame(frame)
        bar.grid(row=3, column=0, columnspan=2, sticky='ew')
        self.full = ttk.Button(bar, text='View full result', command=self.view)
        self.full.pack(side='left')
        self.discuss = ttk.Button(bar, text='Discuss this result', command=self.draft)
        self.discuss.pack(side='left', padx=4)
        self.ask = ttk.Button(bar, text='Ask for review…', command=self.ask_architecture)
        self.ask.pack(side='left', padx=4)
        actions = ttk.Frame(frame)
        actions.grid(row=4, column=0, sticky='w', pady=(4,0))
        self.repeat = ttk.Button(actions, text='Do this again with…', command=self.repeat_search)
        self.repeat.pack(side='left')
        self.original = ttk.Button(actions, text='Select original too', command=self.select_original)
        self.original.pack(side='left', padx=4)
        self.compare = ttk.Button(actions, text='Compare', command=self.compare_selected)
        self.compare.pack(side='left')
        self.pin = ttk.Button(actions, text='Pin to working set', command=self.pin_selected)
        self.pin.pack(side='left', padx=4)
        workflows = ttk.LabelFrame(frame, text=search_workflow.NAME, padding=4)
        workflows.grid(row=5, column=0, columnspan=2, sticky='ew', pady=(7, 0))
        workflows.columnconfigure(1, weight=1)
        self.save_recipe = ttk.Button(workflows, text='Save workflow', command=self.save_workflow)
        self.save_recipe.grid(row=0, column=0, padx=(0, 5))
        self.recipe_choice = ttk.Combobox(workflows, state='readonly', width=28)
        self.recipe_choice.grid(row=0, column=1, sticky='ew')
        self.run_recipe = ttk.Button(workflows, text='Run saved workflow…', command=self.stage_workflow)
        self.run_recipe.grid(row=0, column=2, padx=(5, 0))
        self.recipes = []
        self.older = ttk.Button(bar, text='Older', command=lambda:self.page(self.page_size))
        self.older.pack(side='right')
        self.newer = ttk.Button(bar, text='Newer', command=lambda:self.page(-self.page_size))
        self.newer.pack(side='right', padx=4)
        tree.bind('<<TreeviewSelect>>', lambda _:self.selection_changed())
        tree.bind('<Return>', lambda _:self.view())
        tree.bind('<Double-1>', lambda _:self.view())
        self.offset = 0
        self.refresh_if_open()
        tree.focus_set()

    def refresh_if_open(self):
        if self.window is None:
            return
        previous = self.tree.selection()
        rows = self.panel.history(limit=self.page_size+1, offset=self.offset)
        self.older.configure(state='normal' if len(rows)>self.page_size else 'disabled')
        self.newer.configure(state='normal' if self.offset else 'disabled')
        self.jobs = {row['id']:row for row in rows[:self.page_size]}
        self.tree.delete(*self.tree.get_children())
        for job in self.jobs.values():
            self.insert_row(job)
        if self.jobs:
            chosen = [key for key in previous if key in self.jobs] or [next(iter(self.jobs))]
            self.tree.selection_set(chosen)
            self.tree.focus(chosen[0])
        self.refresh_recipes()
        self.selection_changed()

    def refresh_recipes(self, preferred=None):
        index = self.recipe_choice.current()
        if preferred is None and 0 <= index < len(self.recipes):
            preferred = self.recipes[index]
        try:
            self.recipes = search_workflow.catalog(self.panel.app)
        except (ValueError, RuntimeError, OSError):
            self.recipes = []
        names = [r['literal']+' · '+Path(r['file']).name for r in self.recipes]
        self.recipe_choice.configure(values=[n if names.count(n) == 1 else n+' · '+r['baseline'][:8]
                                            for n, r in zip(names, self.recipes)])
        self.recipe_choice.set('')
        if self.recipes:
            self.recipe_choice.current(self.recipes.index(preferred) if preferred in self.recipes else 0)
        self.run_recipe.configure(state='normal' if self.recipes else 'disabled')

    def save_workflow(self):
        self.panel.sync()
        if self.window is None or len(self.tree.selection()) != 1:
            return
        try:
            recipe = search_workflow.save(self.panel, self.tree.selection()[0])
            self.refresh_recipes(recipe)
            self.notice.set('Workflow saved. Choose Run saved workflow to select another file.')
        except (ValueError, RuntimeError, OSError) as exc:
            self.notice.set(str(exc))

    def stage_workflow(self):
        self.panel.sync()
        if self.window is None:
            return
        index = self.recipe_choice.current()
        if 0 <= index < len(self.recipes):
            try:
                recipe = self.recipes[index]
                baseline = search_workflow.baseline_for(self.panel, recipe, foreground=True)
                self.panel.app.file_search.stage_repeat(baseline, workflow=recipe)
                self.close()
            except (ValueError, RuntimeError, OSError) as exc:
                self.notice.set(str(exc))

    def insert_row(self, job):
        title = job['inputs']['report']
        if job['capability'] == 'windows.search':
            title = Path(job['inputs']['file']).name+' · '+job['inputs']['literal']
        if job['capability'] == 'windows.git' and job['inputs'].get('repository'):
            title += ' · '+Path(job['inputs']['repository']).name
        self.tree.insert('', 'end', iid=job['id'], values=(title, job['started'][:19].replace('T',' '), job['state']))

    def selection_changed(self):
        selection = self.tree.selection()
        job = self.jobs.get(selection[0]) if len(selection) == 1 else None
        pair = ordered_pair([self.jobs[key] for key in selection])
        ready = job and job['state']=='complete' and job['artifacts']
        for button in (self.full, self.discuss):
            button.configure(state='normal' if ready else 'disabled')
        self.ask.configure(state='normal' if ready and job['capability'] != 'delegation.result' else 'disabled')
        self.repeat.configure(state='normal' if ready and job['capability'] == 'windows.search' else 'disabled')
        self.save_recipe.configure(state='normal' if ready and job['capability'] in
                                   ('windows.search', 'windows.search.compare') else 'disabled')
        self.original.configure(state='normal' if ready and job['capability'] == 'windows.search'
                                and job['inputs'].get('repeat_from') else 'disabled')
        self.compare.configure(state='normal' if pair else 'disabled')
        self.pin.configure(state='normal' if self.panel.can_pin(job) else 'disabled')
        if pair:
            self.notice.set('Compare '+Path(pair[0]['inputs']['file']).name+' → '+Path(pair[1]['inputs']['file']).name)
        elif len(selection) > 1:
            self.notice.set('Select exactly one original file search and a rerun made from it.')
        elif job:
            summary = job['summary'].splitlines()
            self.notice.set(summary[0][:180] if summary else job['state'])
        else:
            self.notice.set('Select a saved result.' if self.jobs else 'No saved results in this conversation and project.')

    def pin_selected(self):
        self.panel.sync()
        if self.window is not None and len(self.tree.selection()) == 1 and not self.pin.instate(['disabled']):
            self.panel.pin_report(self.tree.selection()[0])

    def select_original(self):
        self.panel.sync()
        if self.window is None or self.original.instate(['disabled']):
            return
        try:
            rerun = self.panel.selected(self.tree.selection()[0])
            old = self.panel.selected(rerun['inputs']['repeat_from'])
            if not ordered_pair([old, rerun]):
                raise ValueError('The saved original does not match this rerun.')
            if old['id'] not in self.jobs:
                self.jobs[old['id']] = old
                self.insert_row(old)
            self.tree.selection_set(old['id'], rerun['id'])
            self.selection_changed()
        except (ValueError, RuntimeError, OSError) as exc:
            self.notice.set(str(exc))

    def compare_selected(self):
        self.panel.sync()
        if self.window is not None and len(self.tree.selection()) == 2:
            self.panel.compare_searches(*self.tree.selection())

    def page(self, delta):
        self.panel.sync()
        if self.window is not None:
            self.offset = max(0, self.offset+delta)
            self.refresh_if_open()

    def view(self):
        self.panel.sync()
        if self.window is not None and self.tree.selection() and not self.full.instate(['disabled']):
            self.panel.full(self.tree.selection()[0])

    def ask_architecture(self):
        self.panel.sync()
        if self.window and self.tree.selection() and not self.ask.instate(['disabled']):
            self.panel.app.returned_inbox.compose(self.tree.selection()[0])

    def repeat_search(self):
        self.panel.sync()
        if self.window and self.tree.selection() and not self.repeat.instate(['disabled']):
            self.panel.repeat_search(self.tree.selection()[0])

    def draft(self):
        self.panel.sync()
        if self.window is not None and self.tree.selection() and not self.discuss.instate(['disabled']):
            if self.panel.discuss(self.tree.selection()[0]):
                self.close()
                self.panel.app.prompt.focus_set()
            else:
                self.notice.set(self.panel.app.status.get())

    def close(self):
        if self.window is not None:
            self.window.destroy()
            self.window = None
            self.jobs.clear()
