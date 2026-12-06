"""Guided entry into existing project/task controls; no second workflow store."""
import tkinter as tk
from tkinter import ttk, filedialog, simpledialog, messagebox
from tkinter.scrolledtext import ScrolledText
from .local_inventory import inventory
from .state import require
from .policy_console import PolicyWorkbench
from .ui_actions import actions,copy_button,scrolled_body
from .context_console import ContextWorkbench
from .intelligence_console import IntelligenceWorkbench
from .voice_console import VoiceWorkbench
from .workflow_console import WorkflowWorkbench
from . import review_recovery as recovery
from .remote_review import RemoteReview, NOTICE as REMOTE_NOTICE
from .state import uid
from pathlib import Path
import json


class StartWorkbench(WorkflowWorkbench,VoiceWorkbench,IntelligenceWorkbench,ContextWorkbench,PolicyWorkbench):
    def build_start(self):
        book=self.task_page.master
        self.work_book=book
        host=ttk.Frame(book);book.insert(0,host,text='Start here');self.start_page=host
        canvas=tk.Canvas(host,highlightthickness=0,bg='#102331');self.start_canvas=canvas
        scroll=ttk.Scrollbar(host,orient='vertical',command=canvas.yview);scroll.pack(side='right',fill='y')
        canvas.configure(yscrollcommand=scroll.set);canvas.pack(fill='both',expand=True)
        page=ttk.Frame(canvas,padding=12);window=canvas.create_window((0,0),window=page,anchor='nw')
        page.bind('<Configure>',lambda _:canvas.configure(scrollregion=canvas.bbox('all')))
        def fit(event):
            canvas.itemconfigure(window,width=event.width)
            self.wrap_work_labels(page,max(200,event.width-50))
        canvas.bind('<Configure>',fit)
        ttk.Label(page,text='Start with one project and one next action',font=('Segoe UI',16,'bold')).pack(anchor='w')
        ttk.Label(page,text='Public / synthetic work only. You can organise work and prepare drafts now. Sending to models, native actions, microphone and capture are held.',wraplength=950).pack(fill='x',pady=(5,10))
        self.build_workflow_guide(page)
        row=ttk.LabelFrame(page,text='1. Choose or create a project',padding=8);row.pack(fill='x',pady=4)
        self.start_project=ttk.Combobox(row,state='readonly',width=40,postcommand=self.refresh_start);self.start_project.pack(side='left',fill='x',expand=True)
        self.start_project.bind('<<ComboboxSelected>>',lambda _:self.project_action(self.start_select_project))
        ttk.Button(row,text='New project',command=lambda:self.project_action(self.start_new_project)).pack(side='left',padx=5)
        row=ttk.LabelFrame(page,text='2. Set and review project rules',padding=8);row.pack(fill='x',pady=4)
        ttk.Label(row,text='Choose permitted context, enter a revision reason, preview, save, then review the exact saved proposal.',wraplength=950).pack(fill='x')
        ttk.Button(row,text='Open project rules',command=lambda:self.project_action(lambda:self.open_work_tab('Project rules'))).pack(anchor='w')
        row=ttk.LabelFrame(page,text='3. Define a small task',padding=8);row.pack(fill='x',pady=4)
        self.start_objective=tk.StringVar();self.start_next=tk.StringVar()
        for label,var in [('What do you want to achieve?',self.start_objective),('What is the next action?',self.start_next)]:
            ttk.Label(row,text=label).pack(anchor='w');ttk.Entry(row,textvariable=var).pack(fill='x',pady=(0,4))
        ttk.Button(row,text='Save task and open workbench',command=lambda:self.project_action(self.start_create_task)).pack(anchor='e')
        row=ttk.LabelFrame(page,text='4. Review context, then prepare a conversation draft',padding=8);row.pack(fill='x',pady=4)
        ttk.Label(row,text='Open Conversation context to choose task, reviewed notes, search excerpts and eligible history. Preview the exact content and exclusions, then stage it explicitly. The draft opens in Command; nothing is sent or loaded.',wraplength=950).pack(fill='x')
        ttk.Button(row,text='Open project tasks',command=lambda:self.project_action(lambda:self.open_work_tab(self.task_page))).pack(anchor='w',pady=(6,0))
        ttk.Button(row,text='Open conversation context',command=lambda:self.project_action(lambda:self.open_work_tab('Conversation context'))).pack(anchor='w')
        row=ttk.LabelFrame(page,text='5. Prepare the exact intelligence request',padding=8);row.pack(fill='x',pady=4)
        ttk.Label(row,text='After staging, preview and retain the exact request for Qwen4 or GPT account. Preparation grants no execution; all live activation remains held.',wraplength=950).pack(fill='x')
        ttk.Button(row,text='Open intelligence request',command=lambda:self.project_action(self.open_intelligence_request)).pack(anchor='w')
        row=ttk.LabelFrame(page,text='6. Link the request to your task and track its outcome',padding=8);row.pack(fill='x',pady=4)
        ttk.Label(row,text='Return to Project tasks, select the task, refresh prepared requests, enter a link reason, review and save. Inspect authoritative outcomes there. Execution does not mark the task complete; record your own status decision separately. Live execution remains held.',wraplength=950).pack(fill='x')
        ttk.Button(row,text='Open task coordination',command=lambda:self.project_action(lambda:self.open_work_tab(self.task_page))).pack(anchor='w')
        row=ttk.LabelFrame(page,text='7. Reuse a completed answer only after review',padding=8);row.pack(fill='x',pady=4)
        ttk.Label(row,text='Select the completed request in Intelligence request, then open Reuse answer. Select an exact excerpt, preview and save it. Review the saved note in Project resume before explicitly selecting it in a new context. AI-derived assertions are not verified facts.',wraplength=950).pack(fill='x')
        ttk.Button(row,text='Open answer reuse',command=lambda:self.project_action(lambda:self.open_work_tab('Reuse answer'))).pack(anchor='w')
        self.start_summary=tk.StringVar();ttk.Label(page,textvariable=self.start_summary,wraplength=950).pack(fill='x',pady=8)
        actions(page,self,[(label,lambda t=tab:self.open_work_tab(t)) for label,tab in [('Public sources','Projects & retrieval'),('Local image review','Local image review'),('Reviewed notes','Project resume'),('Local data & privacy','Local data & privacy')]],title='Supporting material and inspection')
        self.build_local_data(book)
        self.build_project_rules(book)
        self.build_context(book)
        self.build_intelligence(book)
        self.build_voice_review(book)
        order=['Start here','Project rules','Project tasks','Conversation context','Intelligence request','Reuse answer','Voice review','Projects & retrieval','Project resume','Export / grant','Google manual handoff','Typed owner exchanges','Public source excerpts','Existing owner handoffs','Local image review','Local data & privacy']
        for i,label in enumerate(order):
            tab=next(t for t in book.tabs() if book.tab(t,'text')==label)
            book.insert(i,tab)
        # Always reachable even when the notebook is wider than the window.
        self.start_button=self.nav['Knowledge']
        self.start_button.configure(text='START HERE',command=lambda:self.project_action(self.open_start))
        self.start_button.pack_configure(before=self.nav['Command'])
        book.bind('<<NotebookTabChanged>>',self.start_tab_changed,add='+')
        self.refresh_start()

    def wrap_work_labels(self,parent,width):
        for widget in parent.winfo_children():
            if isinstance(widget,ttk.Label):widget.configure(wraplength=width)
            self.wrap_work_labels(widget,width)

    def refresh_start(self):
        self.start_projects=self.projects.list()
        self.start_project['values']=[p['name']+' · '+p['id'][:8] for p in self.start_projects]
        i=next((i for i,p in enumerate(self.start_projects) if p['id']==self.selected_project),-1)
        if i>=0:self.start_project.current(i)
        else:self.start_project.set('')
        if self.selected_project:
            self.start_summary.set('Selected project: '+self.projects.get(self.selected_project)['name']+'. Open Project tasks to resume saved work. Task status is your local decision, not external owner acceptance.')
        else:self.start_summary.set('No project selected. Create a public project to begin.')
        self.refresh_workflow()

    def start_tab_changed(self,event=None):
        if not self.busy and self.work_book.select()==str(self.start_page):
            self.project_action(self.refresh_start)

    def open_work_tab(self,target):
        if isinstance(target,str):
            target=next(t for t in self.work_book.tabs() if self.work_book.tab(t,'text')==target)
        self.show_page('Knowledge');self.work_book.select(target)

    def open_start(self):
        self.refresh_start();self.open_work_tab(self.start_page)

    def start_select_project(self):
        i=self.start_project.current();require(i>=0,'Select a project first.')
        self.selected_project=self.start_projects[i]['id'];self.refresh_projects();self.refresh_start()

    def start_new_project(self):
        self.new_project();self.refresh_start()

    def start_create_task(self):
        require(self.selected_project is not None,'Create or select a project first.')
        objective=self.start_objective.get().strip();action=self.start_next.get().strip()
        require(bool(objective) and bool(action),'Enter an objective and a next action.')
        d=self.tasks.create(self.selected_project,objective,action,model=self.slot())
        self.task_filter.set('all');self.task_search.set('');self.task_id=d['id'];self.refresh_tasks()
        self.start_objective.set('');self.start_next.set('');self.open_work_tab(self.task_page)
        self.status.set('Task saved. Review unified conversation context, stage it, prepare intelligence, then link the retained request here. Nothing has been sent.')

    def build_remote_review(self,page):
        box=ttk.LabelFrame(page,text='Simulated remote task-status review (local only)',padding=4);box.pack(fill='x',pady=5)
        ttk.Label(box,text=REMOTE_NOTICE,wraplength=1000).pack(fill='x')
        self.remote_fixture=None;self.remote_wire=None;self.remote_preview=None
        actions(box,self,[('Preview selected task metadata',self.remote_begin),('Approve one simulated return',self.remote_approve),('Discard fixture / output',self.remote_discard)])
        self.remote_local_view=ScrolledText(box,height=7,state='disabled',wrap='word');self.remote_local_view.pack(fill='x')
        ttk.Label(box,text='Approved simulated response only (no actual delivery)',wraplength=1000).pack(anchor='w')
        self.remote_output_view=ScrolledText(box,height=4,state='disabled',wrap='word');self.remote_output_view.pack(fill='x')
        self._show(self.remote_local_view,'Select a public/synthetic task with reviewed task-context policy. Start a new local fixture. No remote connection.')
        self._show(self.remote_output_view,'')

    def remote_begin(self):
        d=self._task()
        if self.remote_fixture is None:self.remote_fixture=RemoteReview(self.store,self.release)
        require(self.remote_wire is None,'Discard or complete the existing fixture first.')
        self.remote_preview=None
        self._show(self.remote_local_view,'No verified preview yet.')
        self._show(self.remote_output_view,'')
        self.remote_wire=self.remote_fixture.begin(self.selected_project,d['id'])
        try:self.remote_preview=self.remote_fixture.preview(self.remote_wire)
        except Exception:
            self.remote_fixture.discard();self.remote_wire=None;raise
        self._show(self.remote_local_view,json.dumps(self.remote_preview,indent=2))
        self.status.set('Local fixture preview only. Explicit approval required; nothing returned or sent.')

    def remote_approve(self):
        require(self.remote_preview is not None and self.remote_wire is not None,'Review the exact selected fixture first.')
        d=self._task();p=self.remote_preview
        require(p['request']['project_id']==self.selected_project and p['request']['task_id']==d['id'],'Selected task/project differs from the reviewed fixture.')
        if not messagebox.askyesno('Approve one local simulated metadata response',json.dumps(p,indent=2),parent=self.root):return
        d=self._task()
        require(p['request']['project_id']==self.selected_project and p['request']['task_id']==d['id'],'Selected task/project changed during review.')
        result=self.remote_fixture.approve(self.remote_wire,p['binding'],approved=True)
        self.remote_preview=None;self.remote_wire=None
        self._show(self.remote_local_view,'Fixture consumed. Approval cannot replay. No delivery or persistent authority.')
        self._show(self.remote_output_view,json.dumps(result,indent=2))
        self.status.set('Approved simulated metadata returned locally. No actual transport, execution or task change.')

    def remote_discard(self):
        if self.remote_fixture is not None:self.remote_fixture.discard()
        self.remote_preview=None;self.remote_wire=None
        self._show(self.remote_local_view,'Fixture discarded. Nothing authorized; start a new review to continue.')
        self._show(self.remote_output_view,'')
        self.status.set('Local simulated fixture/output discarded. No task change.')

    def build_local_data(self,book):
        host=ttk.Frame(book,padding=8);book.add(host,text='Local data & privacy')
        page=scrolled_body(host)
        page.bind('<Configure>',lambda event:self.wrap_work_labels(page,max(200,event.width-30)))
        ttk.Label(page,text='What this candidate retains locally',font=('Segoe UI',16,'bold')).pack(anchor='w')
        ttk.Label(page,text='The SQLite database is plaintext, with no automatic expiry or encryption added by JARVIS. Saved conversations, task decisions, reviewed notes / excerpts and receipts remain across restarts. Only use public or synthetic data.',wraplength=950).pack(fill='x',pady=8)
        ttk.Label(page,text='Unsent conversation drafts and image previews stay in this process and are not restored on restart. Saving notes or staging reviewed material can retain evidence records. Removing a source reference does not erase its file, earlier excerpts, history, snapshots or exports.',wraplength=950).pack(fill='x',pady=8)
        row=ttk.Frame(page);row.pack(fill='x')
        ttk.Button(row,text='Inspect this store (read only)',command=lambda:self.project_action(self.inspect_local_data)).pack(side='left')
        self.local_data_view=ScrolledText(page,height=9,state='disabled',wrap='word');self.local_data_view.pack(fill='both',expand=True,pady=8)
        copy_button(page,self,'Copy local-data report',lambda:self.local_data_view.get('1.0','end-1c'))
        actions(page,self,[('Clear current unsent draft',self.clear_current_draft),('Discard image preview',self.clear_image)],title='Clear unsaved material')
        self._show(self.local_data_view,'Choose Inspect to count records in this open database. No source file or other release is opened. Counts are point-in-time; snapshots and exports are excluded.')
        ttk.Label(page,text='Review snapshots contain retained text. Persistent erasure / retention rules are not implemented; history is preserved for audit.',wraplength=950).pack(fill='x')

        self.recovery_preview=None;self.recovery_created=None;self.recovery_restored=None;self.recovery_job=None
        ttk.Label(page,text='Verified local recovery',font=('Segoe UI',14,'bold')).pack(anchor='w',pady=(14,4))
        ttk.Label(page,text=recovery.NOTICE,wraplength=950).pack(fill='x')
        actions(page,self,[('Create named snapshot',self.create_local_snapshot),('Inspect selected snapshot / destination',self.inspect_recovery),('Restore reviewed new copy',self.restore_local_copy)],title='Current isolated review store only')
        ttk.Button(page,text='Discard verification preview',command=self.discard_recovery_preview).pack(anchor='w')
        self.recovery_view=ScrolledText(page,height=11,state='disabled',wrap='word');self.recovery_view.pack(fill='x',pady=6)
        copy_button(page,self,'Copy recovery metadata only (no paths or retained text)',lambda:json.dumps(recovery.metadata_report(self.recovery_preview,self.recovery_created,self.recovery_restored),indent=2))
        self._show(self.recovery_view,'No selected copy verified in this session. Known copy information covers only the copies explicitly inspected or created here. Physical copy total is unknown. Unverified or partial files are not backups.')

    def open_recovery_controls(self):
        self.open_work_tab('Local data & privacy')

    def create_local_snapshot(self):
        current=recovery.review_store(self.release,self.store.path)
        name=simpledialog.askstring('Create isolated snapshot','Choose a new snapshot name (letters, digits, hyphens, underscores).',initialvalue=uid(),parent=self.root)
        if not name:return
        destination=recovery.new_destination(recovery.named_path(current,'snapshots',name))
        if not messagebox.askyesno('Create separate plaintext snapshot',f'Current store: {current}\nNew snapshot: {destination}\n\n{recovery.NOTICE}',parent=self.root):return
        self.recovery_preview=None;self.recovery_created=None
        self._show(self.recovery_view,'Snapshot requested: '+str(destination)+'\nNot verified until the worker completes. An interrupted copy may leave unverified partial files.')
        def done(receipt):
            self.recovery_created=receipt
            self._show(self.recovery_view,'Verified snapshot at completion (not a current integrity guarantee).\nSource: '+receipt['source']+'\nSnapshot: '+receipt['snapshot']+'\nReceipt: '+str(Path(receipt['snapshot']).with_suffix('.receipt.json'))+'\nRelease: '+recovery.VERSION+'\nSchema: '+str(receipt['compatibility']['schema'])+'\nSHA-256: '+receipt['sha256']+'\nLogical SHA-256: '+receipt['logical_sha256']+'\n'+recovery.NOTICE)
            self.status.set('Review snapshot verified; current store unchanged. No restore performed.')
        self.start_project_job(lambda:recovery.create_review_snapshot(self.release,current,name),done)

    def inspect_recovery(self):
        current=recovery.review_store(self.release,self.store.path)
        self.recovery_preview=None
        self._show(self.recovery_view,'No active verified recovery preview.')
        folder=current.parent/'snapshots'
        recovery.directory(folder)
        require(folder.is_dir(),'Create a named snapshot first.')
        source=filedialog.askopenfilename(parent=self.root,title='Select this store snapshot (paired receipt required)',initialdir=folder,filetypes=[('SQLite snapshot','*.sqlite3')])
        if not source:return
        source=recovery.selected_snapshot(current,source)
        name=simpledialog.askstring('Review new recovery destination','Choose a new destination name (letters, digits, hyphens, underscores).',initialvalue=uid(),parent=self.root)
        if not name:return
        destination=recovery.new_destination(recovery.named_path(current,'recoveries',name))
        self._show(self.recovery_view,'Verifying selected snapshot and paired receipt. No restore or write requested.')
        def done(preview):
            self.recovery_preview=preview
            receipt=preview['receipt']
            self._show(self.recovery_view,'VERIFIED PREVIEW - NOT RESTORED\nCurrent store: '+preview['current']+'\nSelected snapshot: '+preview['source']+'\nReceipt: '+preview['receipt_path']+'\nNew destination: '+preview['destination']+'\nRelease: '+preview['release']+'\nSchema: '+str(preview['compatibility']['schema'])+'\nRaw SHA-256: '+receipt['sha256']+'\nLogical SHA-256: '+receipt['logical_sha256']+'\nCompatibility and integrity: matched. '+str(receipt['bytes'])+' bytes.\n'+recovery.NOTICE)
            self.status.set('Verified preview only. Select Restore reviewed new copy to approve separately.')
        self.start_project_job(lambda:recovery.preview_recovery(self.release,current,source,name),done,discardable=True)
        self.recovery_job=self.project_job[0]

    def discard_recovery_preview(self):
        if self.project_job is not None:
            if self.project_job[0]!=self.recovery_job or not self.project_job[3]:return
            self.discard_project_result()
            self._show(self.recovery_view,'Preview discarded. Bounded verification may still be running; wait for it to finish. No restore was requested.')
        elif self.busy:return
        else:self._show(self.recovery_view,'No active verified recovery preview. No restore requested.')
        self.recovery_preview=None

    def restore_local_copy(self):
        current=recovery.review_store(self.release,self.store.path)
        preview=self.recovery_preview
        require(preview is not None,'Inspect the exact snapshot and new destination first.')
        if not messagebox.askyesno('Explicit restore to new destination',f"Restore verified snapshot:\n{preview['source']}\nTo separate NEW copy:\n{preview['destination']}\nSHA-256: {preview['receipt']['sha256']}\n\n{recovery.NOTICE}",parent=self.root):return
        self.recovery_preview=None;self.recovery_restored=None
        self._show(self.recovery_view,'Restore requested to '+preview['destination']+'. Not verified until completion. Partial files are not verified recoveries. Current store remains selected.')
        def done(receipt):
            self.recovery_restored=receipt
            self._show(self.recovery_view,'VERIFIED SEPARATE RECOVERY COPY AT COMPLETION\nSource snapshot: '+receipt['source']+'\nNew copy: '+receipt['snapshot']+'\nReceipt: '+str(Path(receipt['snapshot']).with_suffix('.receipt.json'))+'\nRelease: '+recovery.VERSION+'\nSchema: '+str(receipt['compatibility']['schema'])+'\nSHA-256: '+receipt['sha256']+'\nLogical SHA-256: '+receipt['logical_sha256']+'\nNo Store recovery or switch performed. '+recovery.NOTICE)
            self.status.set('Verified separate recovery copy. No switch, execution, migration or deployment.')
        self.start_project_job(lambda:recovery.restore_review(self.release,current,preview),done)

    def inspect_local_data(self):
        data=inventory(self.store);counts=data['tables'];groups=data['categories']
        lines=['This open candidate database',data['database'],'',
               f"Database size: {data['database_allocated_bytes']:,} bytes (includes reserved space)",
               f"Conversations: {counts['sessions']:,}",f"Model request records: {counts['requests']:,}",
               f"Request history events: {counts['events']:,}",'']
        for label,key in [('Projects','projects'),('Local tasks','tasks'),('Saved resume notes','resume_notes')]:
            item=groups[key];lines.append(f"{label}: {item['records']:,} records / {item['serialized_bytes']:,} stored text bytes")
        lines.extend(['','Counts include retained historical and withdrawn notes.',
                      'Stored text bytes include metadata and decision history; they are not extra database size.',
                      'Other saved settings and receipt types are included in database size.',
                      data['scope'],'','No records changed. No source files inspected.'])
        self._show(self.local_data_view,'\n'.join(lines))
        self.status.set('Current store counted without reading referenced files or changing records.')

    def clear_current_draft(self):
        self.prompt.delete('1.0','end');self._session_drafts.pop(self.session,None);self.update_context()
        self.status.set('Current unsent draft cleared from this process. Saved history, evidence and other drafts remain.')
