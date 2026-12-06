"""Practical project continuity and explicit manual artifact handoff UI."""
import json
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from tkinter.scrolledtext import ScrolledText
from .resume import Resume, KINDS, capture, inspect_dependencies
from .handoff import GoogleHandoff
from .state import require, canon, now
from .connections import REGISTRY
from .release_console import ExportWorkbench
from .task_console import TaskWorkbench
from .ui_actions import actions,scrolled_body


class ContinuityWorkbench(ExportWorkbench,TaskWorkbench):
    def build_workbench(self, book):
        self.resume=Resume(self.store);self.google_handoff=GoogleHandoff(self.store)
        self.resume_observed=None;self.resume_preview_data=None;self.last_resume_stage=None;self.google_request=None;self.google_stage_id=None
        page=ttk.Frame(book,padding=8);book.add(page,text='Project resume')
        page=scrolled_body(page)
        self.resume_note=tk.StringVar(value='Select a public project in Projects & retrieval. Nothing is injected automatically.')
        ttk.Label(page,textvariable=self.resume_note,wraplength=1050).pack(fill='x')
        bar=ttk.Frame(page);bar.pack(fill='x',pady=5)
        self.resume_kind=ttk.Combobox(bar,state='readonly',values=KINDS,width=14);self.resume_kind.set('user_note');self.resume_kind.pack(side='left')
        self.resume_derived=tk.BooleanVar();ttk.Checkbutton(bar,text='Derived interpretation',variable=self.resume_derived).pack(side='left')
        self.resume_replace=tk.BooleanVar();ttk.Checkbutton(bar,text='Supersede selected record',variable=self.resume_replace).pack(side='left')
        self.resume_link=tk.BooleanVar();ttk.Checkbutton(bar,text='Link selected owner exchange',variable=self.resume_link).pack(side='left')
        self.resume_editor=ScrolledText(page,height=4,wrap='word');self.resume_editor.pack(fill='x')
        actions(page,self,[('Save note + selected search excerpts',self.save_resume)])
        self.resume_records=ttk.Treeview(page,columns=('kind','state','text'),show='headings',selectmode='extended',height=6)
        for key,label,width in [('kind','Type',100),('state','Review state',140),('text','Record (select to inspect exact evidence)',650)]:
            self.resume_records.heading(key,text=label);self.resume_records.column(key,width=width)
        self.resume_records.pack(fill='both',expand=True,pady=5);self.resume_records.bind('<<TreeviewSelect>>',self.show_resume)
        actions(page,self,[('Check source files',self.check_resume_sources),('Review selected',self.review_resume),('Preview resume',self.preview_resume)])
        self.resume_preview=ScrolledText(page,height=10,wrap='word',state='disabled');self.resume_preview.pack(fill='both',expand=True,pady=5)
        actions(page,self,[('Stage exact preview',self.stage_resume),('Use staged resume in conversation draft',self.resume_to_draft)])
        actions(page,self,[('Withdraw selected',self.withdraw_resume)],title='Record maintenance')
        ttk.Label(page,text='Quotes remain source data. Reviewed notes are historical snapshots, not independent verification. File checking is explicit; stale/withdrawn records cannot be staged. No automatic cross-project context.',wraplength=1050,style='Muted.TLabel').pack(fill='x')

        page=ttk.Frame(book,padding=8);book.add(page,text='Google manual handoff')
        page=scrolled_body(page)
        ttk.Label(page,text='Prepare public text for your independent Google workflow. This manual handoff tab does not launch Google, send prompts, authenticate or run ACP/MCP. Personal Gemini website replies are not automatically returned here; the separate Antigravity Conversation route has its own readiness.',wraplength=1000).pack(fill='x')
        actions(page,self,[('New standalone draft',self.google_standalone),('Use staged resume',self.google_use_stage),('Open prepared draft',self.google_open)],title='Choose how to start')
        ttk.Label(page,text='Exact public draft (review before preparing; copied text does not establish delivery):').pack(anchor='w')
        self.google_prompt=ScrolledText(page,height=7,wrap='word');self.google_prompt.pack(fill='both',expand=True)
        actions(page,self,[('Prepare exact draft',self.prepare_google),('Copy eligible prompt',self.copy_google)])
        self.google_source=tk.StringVar();sourcebar=ttk.Frame(page);sourcebar.pack(fill='x',pady=5)
        ttk.Label(sourcebar,text='Returned result source/reference:').pack(side='left');ttk.Entry(sourcebar,textvariable=self.google_source).pack(side='left',fill='x',expand=True)
        ttk.Label(page,text='Explicit pasted public/synthetic return; runtime identity and delivery remain unverified:').pack(anchor='w')
        self.google_result=ScrolledText(page,height=6,wrap='word');self.google_result.pack(fill='both',expand=True)
        returns=ttk.Frame(page);returns.pack(fill='x')
        for label,fn in [('Import pasted return',self.import_google),('Save return as unreviewed finding',self.google_finding)]:
            ttk.Button(returns,text=label,command=lambda f=fn:self.project_action(f)).pack(side='left',padx=2)
        self.google_note=tk.StringVar(value='No handoff prepared. Preparation does not authorize external use.');ttk.Label(page,textvariable=self.google_note,wraplength=1000).pack(fill='x',pady=5)
        # Extend the existing owner-exchange page; no second queue or database.
        bar=ttk.Frame(self.exchange_list.master);bar.pack(fill='x')
        for label,fn in [('Record delivery reference',self.exchange_delivery),('Report unknown outcome',lambda:self.exchange_outcome('unknown')),('Record decline',lambda:self.exchange_outcome('declined')),('Withdraw unissued preparation',self.exchange_withdraw)]:
            ttk.Button(bar,text=label,command=lambda f=fn:self.project_action(f)).pack(side='left',padx=2)
        self.refresh_resume()
        self.build_exports(book)
        self.build_tasks(book)

    def refresh_resume(self):
        if not hasattr(self,'resume'):return
        keep=self.resume_records.selection();self.resume_records.delete(*self.resume_records.get_children())
        if not self.selected_project:return
        records=self.resume.list(self.selected_project)
        for d in records:self.resume_records.insert('','end',iid=d['id'],values=(d['kind'],self.resume.status(d,self.resume_observed),d['text'][:120]))
        self.resume_records.selection_set([k for k in keep if self.resume_records.exists(k)])
        self.resume_note.set(self.projects.get(self.selected_project)['name']+' · '+str(len(records))+' records · files '+('checked on explicit action; check again for current status' if self.resume_observed is not None else 'not checked this view; status reflects registered versions'))

    def resume_selected(self):
        keys=list(self.resume_records.selection());require(bool(keys),'select resume records');return keys

    def resume_inspection(self,records):
        require(self.selected_project is not None,'select a project')
        project=self.projects.get(self.selected_project)
        from .resume import observation_records
        admitted=observation_records(self.store,records)
        return lambda:inspect_dependencies(admitted,project)

    def show_resume(self,_=None):
        keys=list(self.resume_records.selection())
        if keys:self._show(self.resume_preview,json.dumps([self.resume.get(k) for k in keys],indent=2,ensure_ascii=False));self.resume_preview_data=None

    def save_resume(self):
        require(self.selected_project is not None,'select a project')
        project=self.projects.get(self.selected_project);body=self.resume_editor.get('1.0','end-1c');kind=self.resume_kind.get()
        hits=[dict(self.hits[i]) for i in self.hit_list.curselection()]
        supersedes=self.resume_selected() if self.resume_replace.get() else []
        links=[self.selected_exchange] if self.resume_link.get() and self.selected_exchange else []
        author_kind='derived' if self.resume_derived.get() else 'user'
        def done(deps):
            d=self.resume.create(project['id'],kind,body,author_kind=author_kind,dependencies=deps,supersedes=supersedes,exchange_ids=links)
            self.refresh_resume();self.resume_records.selection_set(d['id']);self.show_resume();self.status.set('Record saved, awaiting explicit review. Original evidence retained.')
        self.start_project_job(lambda:capture(project,hits),done)

    def review_resume(self):
        keys=self.resume_selected();require(len(keys)==1,'review one exact record at a time');d=self.resume.get(keys[0])
        self._show(self.resume_preview,json.dumps(d,indent=2,ensure_ascii=False))
        if not messagebox.askyesno('Review exact record','Have you reviewed this exact note, attribution and source excerpts? This is your review, not independent owner verification.',parent=self.root):return
        def done(observed):
            self.resume.review(d['id'],d['binding'],observed);self.resume_observed=observed;self.refresh_resume();self.status.set('Exact record reviewed by user. No provider or external owner acceptance inferred.')
        self.start_project_job(self.resume_inspection([d]),done)

    def withdraw_resume(self):
        keys=self.resume_selected();require(len(keys)==1,'select one record');self.resume.withdraw(keys[0]);self.refresh_resume();self.status.set('Record withdrawn from reuse; original text/evidence retained.')

    def check_resume_sources(self):
        require(self.selected_project is not None,'select a project');records=self.resume.list(self.selected_project)
        def done(result):self.resume_observed=result;self.refresh_resume();self.status.set('Explicit source check complete. Changed/unavailable dependencies excluded.')
        self.start_project_job(self.resume_inspection(records),done)

    def preview_resume(self):
        from .project_policy import Policies
        policy_binding=Policies(self.store).admit(self.selected_project,'reviewed_notes')
        keys=self.resume_selected();project=self.selected_project;records=[self.resume.get(k) for k in keys]
        def done(observed):
            Policies(self.store).admit(project,'reviewed_notes',policy_binding)
            exact=self.resume.preview(project,keys,observed);self.resume_preview_data=(project,keys,exact,policy_binding)
            self._show(self.resume_preview,exact);self.status.set('Review exact resume payload: '+str(len(exact.encode()))+' bytes. Other records omitted. Nothing staged or dispatched.')
        self.start_project_job(self.resume_inspection(records),done)

    def stage_resume(self):
        require(self.resume_preview_data is not None,'preview and inspect exact resume first')
        project,keys,exact,policy_binding=self.resume_preview_data;session=self.session
        from .project_policy import Policies
        Policies(self.store).admit(project,'reviewed_notes',policy_binding)
        require(project==self.selected_project,'selected project changed')
        if not messagebox.askyesno('Stage reviewed resume',str(len(exact.encode()))+' exact UTF-8 bytes will be retained for this project conversation. No model call. Continue?',parent=self.root):return
        records=[self.resume.get(k) for k in keys]
        def done(observed):
            self.last_resume_stage=self.resume.stage(project,session,keys,observed,exact,policy_binding=policy_binding)
            self.status.set('Resume staged in this conversation: '+self.last_resume_stage['id'][:12]+'. Ready for manual handoff; no inference or automatic prompt injection.')
        self.start_project_job(self.resume_inspection(records),done)

    def google_use_stage(self):
        require(self.last_resume_stage is not None and self.last_resume_stage['project_id']==self.selected_project,'stage a resume for this project first')
        from .project_policy import require_stage_policy
        require_stage_policy(self.store,self.last_resume_stage)
        self.google_prompt.delete('1.0','end');self.google_prompt.insert('1.0',self.last_resume_stage['payload'])
        self.google_stage_id=self.last_resume_stage['id']
        self.google_note.set('Draft explicitly linked to stage '+self.google_stage_id+'. Editing does not remove this link; restage or use New standalone draft.')

    def google_standalone(self):
        self.google_prompt.delete('1.0','end');self.google_stage_id=None;self.google_request=None
        self.google_note.set('New standalone user-authored public draft. No resume/source provenance inferred from arbitrary text. Existing exchanges preserved.')

    def google_open(self):
        d=self.selected_google();self.google_prompt.delete('1.0','end');self.google_prompt.insert('1.0',d['plan']['inputs']['prompt'])
        self.google_stage_id=d['plan']['inputs']['stage_id'];self.google_request=d['id']
        self.google_note.set('Retained draft '+d['id']+' · '+d['state']+' · historical inspection; copy rechecks eligibility. Stage link '+str(self.google_stage_id))

    def resume_to_draft(self):
        stage=self.last_resume_stage
        require(stage is not None and stage['project_id']==self.selected_project and stage['session']==self.session,'stage a resume for this conversation first')
        from .project_policy import require_stage_policy
        require_stage_policy(self.store,stage)
        from .state import question_bound
        question_bound('public',self.slot(),stage['payload'])
        records=[self.resume.get(k) for k in stage['records']]
        def done(observed):
            require_stage_policy(self.store,stage)
            require(self.resume.preview(stage['project_id'],stage['records'],observed)==stage['payload'],'staged context changed; preview and stage again')
            self.prompt.delete('1.0','end');self.prompt.insert('1.0',stage['payload']);self.update_context();self.show_page('Command')
            self.status.set('Exact reviewed resume copied to this conversation draft. Nothing sent; provider remains held.')
        self.start_project_job(self.resume_inspection(records),done)

    def prepare_google(self):
        require(self.selected_project is not None,'select a public project')
        prompt=self.google_prompt.get('1.0','end-1c')
        stage_id=self.google_stage_id
        project=self.selected_project
        def done(observed):
            require(self.selected_project==project and self.google_stage_id==stage_id and self.google_prompt.get('1.0','end-1c')==prompt,'draft/selection changed during preparation')
            d=self.google_handoff.prepare(project,prompt,stage_id,observed)
            self.google_request=d['id'];self.selected_exchange=d['id'];self.refresh_exchanges()
            self.google_note.set('Prepared '+d['id']+' · '+str(len(prompt.encode()))+' bytes · binding '+d['binding']+' · not delivered')
        if stage_id:
            from .resume import STAGE, check_stage
            row=self.store.db.execute('SELECT value FROM settings WHERE key=?',(STAGE+stage_id,)).fetchone();require(row is not None,'linked stage missing')
            stage=check_stage(json.loads(row[0]));require(stage['project_id']==project and stage['payload'] in prompt,'linked resume edited or mismatched; restage, or explicitly start a new standalone draft')
            from .project_policy import require_stage_policy
            require_stage_policy(self.store,stage)
            records=[self.resume.get(k) for k in stage['records']]
            self.start_project_job(self.resume_inspection(records),done)
        else:done({})

    def selected_google(self):
        key=self.selected_exchange or self.google_request;require(key is not None,'select a prepared Google exchange')
        d=self.exchanges.get(key);require(d['plan']['connection']=='google-manual' and d.get('project_id')==self.selected_project,'select a Google handoff for this project in Typed owner exchanges');return d

    def copy_google(self):
        d=self.selected_google();project=self.selected_project;exact=d['plan']['inputs']['prompt']
        require(self.google_prompt.get('1.0','end-1c')==exact and self.google_stage_id==d['plan']['inputs']['stage_id'],'open and inspect the exact prepared draft; edits require preparation again')
        records=self.google_handoff.release_records(d['id'],project,d['binding'])
        def done(observed):
            require(self.selected_project==project and self.selected_google()['id']==d['id'] and self.google_prompt.get('1.0','end-1c')==exact and self.google_stage_id==d['plan']['inputs']['stage_id'],'request/draft selection changed before release')
            released=self.google_handoff.release_payload(d['id'],project,d['binding'],observed)
            self.root.clipboard_clear();self.root.clipboard_append(released)
            self.google_note.set('Exact eligible prompt copied locally. No delivery, Google invocation or permission expansion. Already copied bytes cannot be recalled.')
        self.start_project_job(self.resume_inspection(records),done)

    def import_google(self):
        d=self.selected_google();self.google_handoff.import_result(d['id'],self.google_result.get('1.0','end-1c'),self.google_source.get())
        self.refresh_exchanges();self.google_note.set('User-supplied result retained as unverified. No runtime receipt or owner acceptance claimed.')

    def google_finding(self):
        d=self.google_handoff.save_finding(self.selected_google()['id']);self.refresh_resume();self.resume_records.selection_set(d['id']);self.show_resume()
        self.google_note.set('Imported finding saved for explicit review, linked to original request and unverified return.')

    def exchange_delivery(self):
        require(self.selected_exchange is not None,'select exchange');d=self.exchanges.get(self.selected_exchange)
        ref=simpledialog.askstring('Unverified delivery reference','Public/synthetic receipt reference (this does not verify delivery):',parent=self.root)
        if ref:
            self.exchanges.report_delivery(d['id'],dict(binding=d['binding'],owner=d['plan']['owner'],transport=REGISTRY[d['plan']['connection']].transport,execution_identity=d['plan']['execution_identity'],reference=ref,reported_at=now(),status='reported_unverified'));self.refresh_exchanges()

    def exchange_outcome(self,state):
        require(self.selected_exchange is not None,'select exchange')
        detail=simpledialog.askstring('Reported '+state,'Public/synthetic reason or source reference; no automatic retry:',parent=self.root)
        if detail:self.exchanges.report_outcome(self.selected_exchange,state,detail);self.refresh_exchanges()

    def exchange_withdraw(self):
        require(self.selected_exchange is not None,'select exchange');self.exchanges.withdraw(self.selected_exchange);self.refresh_exchanges()
