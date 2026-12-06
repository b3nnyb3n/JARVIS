"""Integrated Skills preview with an isolated Store and the existing execution holds."""
from pathlib import Path
from tempfile import TemporaryDirectory
import tkinter as tk
from tkinter import ttk

from .combined_preview import PreviewActivation, PreviewConsole
from .composition import open_state
from .skill_draft_ui import DraftStudio
from .skill_exchange_ui import ExchangeStudio
from .skills_runtime import Needs, need_label
from .state_paths import directory
from .state import GateError, require


class SkillsConsole(PreviewConsole):
    def __init__(self, root, store, activation):
        super().__init__(root, store, activation)
        self.skill_library_path = Path(store.path).parent / 'skill-library'
        self.skill_needs = Needs(store)
        from .skills_integration import bind_workspace
        bind_workspace(self)
        self.active_skill_need = None
        self.skills_tab = ttk.Frame(self.work_book, padding=6)
        self.work_book.add(self.skills_tab, text='Skills')
        self.skills_book = ttk.Notebook(self.skills_tab)
        self.skills_book.pack(fill='both', expand=True)
        exchange = ttk.Frame(self.skills_book)
        self.skills_book.add(exchange, text='External authoring and library')
        self.exchange_studio = ExchangeStudio(exchange, self, self.skill_library_path)
        self.draft_studio = DraftStudio(self.skills_book, self)
        self.skills_book.add(self.draft_studio, text='Short in-app drafts')
        needs = ttk.Frame(self.skills_book, padding=10)
        self.skills_book.add(needs, text='Saved needs')
        ttk.Label(needs, text='Skill needs in this conversation').pack(anchor='w')
        self.need_rows = tk.Listbox(needs, exportselection=False)
        self.need_rows.pack(fill='both', expand=True, pady=6)
        buttons = ttk.Frame(needs)
        buttons.pack(anchor='w')
        ttk.Button(buttons, text='Refresh needs', command=self.refresh_skill_needs).pack(side='left')
        ttk.Button(buttons, text='Continue selected need', command=self.resume_skill_need).pack(side='left')
        self.skills_book.bind('<<NotebookTabChanged>>', lambda _: self.refresh_skill_needs(), add='+')
        self.skills_button = ttk.Button(self.capabilities_btn.master, text='Skills', command=self.open_skills)
        self.skills_button.pack(side='left', before=self.capabilities_btn, padx=(0, 6))
        root.title('JARVIS 0.42.32 | Skills workspace preview')
        self.open_skills()

    def stage_published_skill(self, selection):
        from .skills_integration import stage_published
        return stage_published(self, selection)

    def choose_brain(self, slot):
        before = self.slot() if hasattr(self, 'skills_trust') else None
        super().choose_brain(slot)
        if before is not None:
            from .skills_integration import switch_route
            switch_route(self, before)

    def skills_scope(self):
        self.skills_trust._session(self.session)
        require(not self.selected_project, 'Use Saved needs in a standalone public conversation.')

    def open_skills(self):
        self.open_work_tab(self.skills_tab)
        self.skills_book.select(0)
        return True

    def open_need(self, need):
        self.open_skills()
        ready = self.exchange_studio.prefill_need(need['objective'], need['id'])
        if ready:
            self.active_skill_need = need['id']
        self.refresh_skill_needs()
        return ready

    def refresh_skill_needs(self):
        if not hasattr(self, 'need_rows'):
            return
        self.visible_needs = self.skill_needs.list(self.session)
        self.need_rows.delete(0, 'end')
        for item in self.visible_needs:
            self.need_rows.insert('end', need_label(item))

    def resume_skill_need(self):
        try:
            self.skills_scope()
        except GateError as exc:
            self.status.set(str(exc))
            return
        selection = self.need_rows.curselection()
        if selection:
            ident = self.visible_needs[selection[0]]['id']
            need = next((item for item in self.skill_needs.list(self.session) if item['id']==ident), None)
            if need is None:
                self.status.set('Reopen Saved needs in the originating conversation.')
                return
            if not need['requests']:
                self.open_need(need)
                return
            if not self.open_skills():
                return
            studio = self.exchange_studio
            if not studio._guard():
                return
            self.skills_book.select(0)
            studio.tabs.select(studio.browse)
            try:
                from jarvis.skill_exchange import list_requests
                # list_requests verifies the issued records and orders newest first.
                issued = [r for r in list_requests(studio.library) if r['request_id'] in need['requests']]
                require({r['request_id'] for r in issued} == set(need['requests']),
                        'An issued packet is missing. Inspect the library before continuing.')
                request = issued[0]
                request_id = request['request_id']
                origin = request.get('origin') or {}
                require(origin.get('session')==self.session and origin.get('need_id')==ident,
                        'This packet belongs to a different skill request.')
                returned = [r['revision'] for r in need['returns'] if r['request']==request_id]
                revision = returned[-1] if returned else None
                studio.filter.set('')
                studio.refresh(select=revision)
                choice = request['title']+' · '+request_id
                require(choice in studio.requests.cget('values'), 'The original packet could not be selected.')
                studio.request_choice.set(choice)
                if revision:
                    require(any(r['revision']==revision and r.get('request_id')==request_id for r in studio.records)
                            and studio.tree.selection(), 'The returned revision is unavailable in this library.')
                    studio._select()
                    studio.status.set('Opened the returned skill set. Choose a skill to review its procedure and sources.')
                else:
                    studio.status.set('Original packet selected. Use Import returned ZIP or Import returned folder.')
            except (GateError, ValueError, OSError) as exc:
                studio.status.set(str(exc))

    def skills_packet_prepared(self, request_id, need_id):
        self.skills_origins.reconcile(self.skill_library_path)
        self.refresh_skill_needs()

    def skills_set_imported(self, request_id, revision):
        self.skills_origins.reconcile(self.skill_library_path)
        self.refresh_skill_needs()

    def close(self):
        studio = getattr(self, 'exchange_studio', None)
        if studio is not None and getattr(studio, 'busy', False):
            self.status.set('Finishing the skill file operation before closing.')
            self.root.after(250, self.close)
            return
        super().close()


def run(release, manifest_hash, *, smoke=False):
    sandboxes = directory(release / 'review-sandboxes', create=True)

    def show(folder):
        activation = PreviewActivation(release, folder, manifest_hash)
        with open_state(activation) as store:
            root = tk.Tk()
            if smoke:
                root.withdraw()
            app = SkillsConsole(root, store, activation)
            if smoke:
                from .skills_review_smoke import exercise
                try:
                    exercise(app)
                finally:
                    app.close()
            else:
                root.mainloop()

    if smoke:
        with TemporaryDirectory(prefix='skills-smoke-', dir=sandboxes) as tmp:
            show(Path(tmp))
    else:
        show(sandboxes / 'skills-workspace')
