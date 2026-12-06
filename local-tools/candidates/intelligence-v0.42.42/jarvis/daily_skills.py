import tkinter as tk
from tkinter import ttk

from jarvis.composition import prepare
from jarvis.projects import Projects
from jarvis.skill_draft_ui import DraftStudio
from jarvis.skill_exchange_ui import ExchangeStudio
from jarvis.skills import owner_guard
from jarvis.skills_integration import bind_workspace, stage_published, switch_route
from jarvis.skills_runtime import Needs, act, commands, need_label
from jarvis.spoken import SpokenConsole
from jarvis.state import GateError, require



from .source_review import PacketReview

class ScopedExchange(ExchangeStudio):
    def __init__(self, parent, app, library):
        self.skills_session = app.session
        self.packet_review = PacketReview()
        super().__init__(parent, app, library)

    def _guard(self):
        try:
            self.app.skills_scope()
        except GateError as exc:
            self.status.set(str(exc))
            return False
        return self.skills_session == self.app.session and super()._guard()

    def _start(self, kind, op, args, kwargs, need=None, subject=None):
        if not self._guard():
            return
        from . import skill_exchange as exchange
        from tkinter import messagebox
        if kind in ('import', 'intake', 'pdf_page', 'prepare'):
            try:
                exchange._source_boundary(exchange._absolute(args[0]))
            except (OSError, ValueError) as exc:
                self.status.set(str(exc))
                return
        if kind == 'import' and not messagebox.askyesno('Import public skill package',
                'Import this public, shareable package into your local Skills library?\n'+str(args[0]),
                parent=self.host, default='no'):
            return
        if kind == 'prepare':
            kwargs = dict(kwargs, review=self.packet_review.request)
        return super()._start(kind, op, args, kwargs, need, subject)

    def _poll(self):
        self.packet_review.poll(self)
        return super()._poll()

class ReviewTools:
    """A stage-only facade; there is no job creator, handler or external destination."""
    active = False
    window = None

    def __init__(self,app):
        self.app = app

    def open(self):
        self.app.status.set('New Workbench tools are available for review only.')

    def stage(self,capability,prompt=None,strength=None):
        from jarvis.combined_workbench import CAPABILITIES
        from .image_actions import MODES
        if capability in MODES:
            return self.app.creation.stage(capability,prompt,strength)
        self.app.skills_scope()
        require(capability in CAPABILITIES, 'Choose an exact registered capability.')
        self.app.status.set('Reviewed Workbench tool: '+CAPABILITIES[capability].title)
        return self.app.status.get()

    def result_summary(self):
        return self.app.creation.result_summary()

class ScopedDraft(DraftStudio):
    def _public(self):
        self.app.skills_scope()
        super()._public()

    def _try(self,action):
        try:
            self.app.skills_scope()
        except GateError as exc:
            self.status.set(str(exc))
            return
        return super()._try(action)



class DailySkillsConsole(SpokenConsole):
    def __init__(self, root, store, activation):
        self.skills_tab = self.exchange_studio = self.skills_book = None
        self.skills_session = self.active_skill_need = None
        super().__init__(root, store, activation)
        self.combined = ReviewTools(self)
        self.skill_library_path = store.path.parent/'skill-library'
        bind_workspace(self)
        self.skill_needs = Needs(store)
        self.skills_tab = ttk.Frame(self.work_book,padding=5)
        self.work_book.add(self.skills_tab,text='Skills')
        self.skills_gate = ttk.Frame(self.skills_tab,padding=8)
        self.gate_notice = tk.StringVar(self.skills_gate)
        ttk.Label(self.skills_gate,textvariable=self.gate_notice,wraplength=620).pack(anchor='w')
        self.standalone_button = ttk.Button(self.skills_gate,text='Clear project selection and open standalone Skills',
                                            command=self.enter_standalone)
        self.standalone_button.pack(anchor='w',pady=5)
        self.skills_button = ttk.Button(self.workspace_guide_btn.master,text='Skills',command=self.open_skills)
        self.skills_button.pack(anchor='w',before=self.workspace_guide_btn,padx=(0,6))
        from .operator_terminal import TerminalPanel
        from .network_conversation import ConversationNetworkPanel
        self.terminal_tab = TerminalPanel(self.work_book,activation)
        self.network_tab = ConversationNetworkPanel(self.work_book,self)
        from .conversation_search import LABEL
        self.file_search_button = ttk.Button(self.workspace_guide_btn.master, text=LABEL,
                                             command=lambda:self.network_tab.start(LABEL))
        self.file_search_button.pack(anchor='w', before=self.workspace_guide_btn)
        self.work_book.add(self.terminal_tab,text='Terminal')
        self.work_book.add(self.network_tab,text='Network tools')
        header = self.phase_header
        self.terminal_button = ttk.Button(header,text='Terminal',command=lambda:self.open_work_tab(self.terminal_tab))
        self.network_button = ttk.Button(header,text='Network tools',command=lambda:self.open_work_tab(self.network_tab))
        self.terminal_button.pack(side='left',padx=(12,4))
        self.network_button.pack(side='left')
        self.network_tab.render()
        from .realvis_conversation import ImageCreation
        self.creation = ImageCreation(self)
        self.workspace_assistant.controls.write_inventory(store.path.parent/'workspace-control-inventory.json')
        self.work_book.bind('<<NotebookTabChanged>>',self._tab_changed,add='+')

    def render(self):
        super().render()
        if getattr(self, 'network_tab', None) is not None:
            self.network_tab.render()
        if getattr(self,"creation",None):
            self.creation.render()

    def send(self, *, input_mode='typed'):
        from .workspace_intent import stop_requested
        if stop_requested(self.prompt.get('1.0','end-1c')):
            return super().send(input_mode=input_mode)
        network = getattr(self, 'network_tab', None)
        if network is not None and not self.busy:
            if getattr(self, 'conversation_image', None) and self.conversation_image.blocks_text():
                return
            if network.command(self.prompt.get('1.0','end-1c')):
                return
        return super().send(input_mode=input_mode)

    def skills_scope(self):
        owner_guard(self.store)
        require(self.store.session(self.session)['mode']=='public' and not self.selected_project
                and not Projects(self.store).bound(self.session),'Skills require a standalone public conversation.')

    def _clear_scope_view(self):
        if self.skills_book is None:
            return
        # A validated packet worker may finish its originating operation. Never
        # expose its widgets or retained edit buffer in another conversation.
        self.skills_book.pack_forget()
        if self.exchange_studio.busy:
            self.root.after(150,self._sync_scope)
            return
        self.skills_book.destroy()
        self.skills_book = self.exchange_studio = self.skills_session = None
        self.active_skill_need = None

    def _sync_scope(self):
        if self.skills_tab is None or self.skills_book is None:
            return
        try:
            self.skills_scope()
            require(self.skills_session==self.session,'The active conversation changed.')
        except GateError:
            self._clear_scope_view()

    def refresh_sessions(self,session):
        super().refresh_sessions(session)
        self._sync_scope()

    def select_session(self,event=None):
        super().select_session(event)
        self._sync_scope()

    @property
    def selected_project(self):
        return getattr(self,'_selected_project',None)

    @selected_project.setter
    def selected_project(self,value):
        self._selected_project = value
        self._sync_scope()

    def _tab_changed(self,_event):
        if getattr(self,'creation',None) and self.work_book.select()==str(self.creation.tab):
            self.creation.sync()
        if self.skills_tab is not None and self.work_book.select()==str(self.skills_tab):
            self.open_skills()

    def enter_standalone(self):
        require(not self.busy and self.store.lane.current is None,
                'Finish the current operation first.')
        require(self.store.session(self.session)['mode']=='public' and not self.projects.bound(self.session),
                'Open a new standalone public conversation to use Skills.')
        self.selected_project = None
        self.project_choice.set('')
        return self.open_skills()

    def open_skills(self):
        try:
            self.skills_scope()
            self._sync_scope()
            require(not self.skills_book or self.skills_session==self.session,
                    'The originating file job is finishing.')
            self.skills_gate.pack_forget()
            if self.skills_book is None:
                self.skills_session = self.session
                self.skills_book = ttk.Notebook(self.skills_tab)
                self.skills_book.pack(fill='both',expand=True)
                external = ttk.Frame(self.skills_book)
                self.skills_book.add(external,text='External authoring and library')
                self.exchange_studio = ScopedExchange(external,self,self.skill_library_path)
                self.draft_studio = ScopedDraft(self.skills_book,self)
                self.skills_book.add(self.draft_studio,text='Short in-app drafts')
                needs = ttk.Frame(self.skills_book)
                self.skills_book.add(needs,text='Saved needs')
                self.need_rows = tk.Listbox(needs,exportselection=False)
                self.need_rows.pack(fill='both',expand=True)
                ttk.Button(needs,text='Continue selected need',command=self.resume_skill_need).pack(anchor='w')
                self.skills_book.bind('<<NotebookTabChanged>>',lambda _:self.refresh_skill_needs(),add='+')
                self.refresh_skill_needs()
                self.exchange_studio.tabs.select(self.exchange_studio.browse)
            if self.page!='Knowledge' or self.work_book.select()!=str(self.skills_tab):
                self.open_work_tab(self.skills_tab)
            return True
        except GateError as exc:
            self.status.set(str(exc))
            self._sync_scope()
            if self.skills_tab is not None:
                unbound = self.store.session(self.session)['mode']=='public' and not self.projects.bound(self.session)
                self.gate_notice.set('A project is selected in this console.' if unbound and self.selected_project
                                     else 'Open a standalone public conversation to use Skills.')
                self.standalone_button.configure(state='normal' if unbound and self.selected_project else 'disabled')
                self.skills_gate.pack(fill='x')
                if self.page!='Knowledge' or self.work_book.select()!=str(self.skills_tab):
                    self.open_work_tab(self.skills_tab)
            return False

    def open_need(self,need):
        if not self.open_skills():
            return False
        self.skills_book.select(0)
        ready = self.exchange_studio.prefill_need(need['objective'],need['id'])
        if ready:
            self.active_skill_need = need['id']
        self.refresh_skill_needs()
        return ready

    def refresh_skill_needs(self):
        if self.skills_book is None:
            return
        try:
            self.skills_scope()
        except GateError:
            self._sync_scope()
            return
        self.visible_needs = self.skill_needs.list(self.session)
        self.need_rows.delete(0,'end')
        for need in self.visible_needs:
            self.need_rows.insert('end',need_label(need))

    def resume_skill_need(self):
        self.skills_scope()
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

    def stage_published_skill(self,selection):
        self.skills_scope()
        return stage_published(self,selection)

    def choose_brain(self,slot):
        before = self.slot() if hasattr(self,'skills_trust') else None
        super().choose_brain(slot)
        if before is not None:
            switch_route(self,before)

    def skills_packet_prepared(self, request_id, need_id):
        self.skills_origins.reconcile(self.skill_library_path)
        self.refresh_skill_needs()

    def skills_set_imported(self, request_id, revision):
        self.skills_origins.reconcile(self.skill_library_path)
        self.refresh_skill_needs()

    def close(self):
        if getattr(self,"creation",None) and self.creation.active:
            self.creation.cancel.set()
            self.status.set("Stopping the owned image renderer…")
            self.root.after(150,self.close)
            return
        network = getattr(self,'network_tab',None)
        if network is not None and network.running:
            network.cancel.set()
            self.status.set('Closing when the current network report finishes.')
            self.root.after(150,self.close)
            return
        if self.exchange_studio is not None and self.exchange_studio.busy:
            self.status.set('Finishing the current Skills file operation before closing.')
            self.root.after(120,self.close)
            return
        super().close()
