"""The operator's review, file transfer, and return inbox for one specialist route."""
from pathlib import Path
import os
import tkinter as tk
from tkinter import ttk, filedialog

from .delegation import (CATEGORIES, MODES, LABEL, LIMIT, Returns, projection, recommend, scope)
from .state import now, require, uid
from .state_paths import VerifiedFile, directory


class DelegationPanel(ttk.Frame):
    def __init__(self,parent,app):
        super().__init__(parent,padding=8)
        self.app=app
        self.service=Returns(app)
        self.origin_ref=None
        self.viewer=None
        self.draft_id=uid()
        self.known={}
        self.columnconfigure(0,weight=1)
        self.rowconfigure(5,weight=1)
        head=ttk.Frame(self)
        head.grid(row=0,column=0,sticky='ew')
        self.category=self.choice(head,'Category',CATEGORIES)
        self.mode=self.choice(head,'Mode',MODES)
        self.uses=self.choice(head,'Exports',('1','2','3','4','5'))
        self.recommendation=tk.StringVar(self)
        ttk.Label(self,textvariable=self.recommendation,wraplength=850).grid(row=1,column=0,sticky='w',pady=3)
        ttk.Label(self,text='Public objective to share with Architecture Jarvis').grid(row=2,column=0,sticky='w')
        self.objective=tk.Text(self,height=3,wrap='word',undo=True)
        self.objective.grid(row=3,column=0,sticky='ew')
        actions=ttk.Frame(self); actions.grid(row=4,column=0,sticky='w',pady=4)
        self.allow=self.button(actions,'Grant category for 1 hour',self.grant)
        self.button(actions,'Revoke grant',self.revoke)
        self.prepare=self.button(actions,'Prepare transfer',self.create)
        self.send_review=self.button(actions,'Send review to Architecture',self.send_to_architecture)
        self.button(actions,'Notify unsent review',self.notify_waiting)
        self.tree=ttk.Treeview(self,columns=('task','mode','state'),show='headings',height=4,selectmode='browse')
        for key,label,width in [('task','Objective',290),('mode','Mode',85),('state','Communication',130)]:
            self.tree.heading(key,text=label);self.tree.column(key,width=width,minwidth=60,stretch=key=='task')
        self.tree.grid(row=5,column=0,sticky='nsew')
        self.tree.bind('<<TreeviewSelect>>',lambda _:self.describe())
        self.detail=tk.StringVar(self)
        ttk.Label(self,textvariable=self.detail,wraplength=860).grid(row=6,column=0,sticky='w',pady=3)
        transfer=ttk.Frame(self);transfer.grid(row=7,column=0,sticky='w')
        self.button(transfer,'Open transfer folder',self.folder)
        self.button(transfer,'Reconcile export',self.reconcile)
        self.button(transfer,'I submitted it',lambda:self.mark('OWNER_SUBMITTED'))
        self.import_button=self.button(transfer,'Import reply…',self.choose)
        self.button(transfer,'Deliver saved result',self.deliver)
        self.button(transfer,'Stop waiting',lambda:self.mark('STOP'))
        self.button(transfer,'Evidence',self.evidence)
        self.notice=tk.StringVar(self)
        ttk.Label(self,textvariable=self.notice,wraplength=860).grid(row=8,column=0,sticky='w',pady=3)
        for picker in (self.category,self.mode,self.uses):
            picker.bind('<<ComboboxSelected>>',lambda _:self.safe(self.terms))
        from .architecture_inbox import ReviewMonitor
        self.reviews=ReviewMonitor(self)

    def send_to_architecture(self):
        key=self.draft_id
        objective=self.objective.get('1.0','end-1c').strip()
        self.reviews.send(key,objective)
        self.draft_id=uid()
        self.objective.delete('1.0','end')
        self.refresh(key)
        self.notice.set('Request published to the Architecture inbox. JARVIS is checking for its reply.')

    def notify_waiting(self):
        self.reviews.notify_waiting(self.chosen()['offer']['task_id'])
        self.notice.set('Notifying Architecture about the existing request.')

    def choice(self,parent,label,values):
        ttk.Label(parent,text=label).pack(side='left',padx=(0,3))
        box=ttk.Combobox(parent,values=values,width=max(map(len,values)),state='readonly')
        box.current(0);box.pack(side='left',padx=(0,8))
        return box

    def safe(self,fn):
        try:return fn()
        except (OSError,ValueError,RuntimeError) as exc:
            self.notice.set(str(exc));self.app.status.set(str(exc))

    def button(self,parent,label,fn):
        b=ttk.Button(parent,text=label,command=lambda:self.safe(fn));b.pack(side='left',padx=(0,4))
        return b

    def sync(self):
        current=(self.app.session,self.app.selected_project,self.app.projects.bound(self.app.session))
        if current!=self.origin_ref:
            self.origin_ref=current
            if self.viewer and self.viewer.winfo_exists():self.viewer.destroy()
            self.objective.delete('1.0','end')
            self.draft_id=uid()
            self.notice.set('')
            self.tree.delete(*self.tree.get_children())
            self.known={}
            self.detail.set('')
            self.safe(self.service.reconcile_inbox)
        self.refresh()

    def terms(self):
        result=recommend(self.category.get())
        grant,decision=self.service.permission(scope(self.service.origin(),self.category.get(),self.mode.get()))
        remaining=f" · {grant['limit']-grant['used']} exports left" if grant else ''
        self.recommendation.set(f"Recommended: Architecture Jarvis · manual file transfer · {result['capability']} "
                                f"External availability unconfirmed. Permission: {decision}{remaining}. "
                                "The grant enables manual transfers. Send review authorizes one public request to Architecture and automatic reply collection.")

    def refresh(self,select=None):
        select=select or next(iter(self.tree.selection()),None)
        try:
            self.terms()
            items=self.service.tasks(self.service.origin())
        except (ValueError,RuntimeError) as exc:
            items=[];self.recommendation.set(str(exc))
        self.known={t['offer']['task_id']:t for t in items}
        self.tree.delete(*self.tree.get_children())
        for key,t in self.known.items():
            o=t['offer']
            try:state=projection(t)['communication']
            except RuntimeError:state='reconciliation required'
            self.tree.insert('','end',iid=key,values=(o['objective'][:75],o['mode'],state))
        if items:self.tree.selection_set(select if select in self.known else next(iter(self.known)))
        self.describe()

        if getattr(self.app, 'conversation_resume', None):
            self.app.conversation_resume.refresh()

    def chosen(self):
        selected=self.tree.selection()
        require(selected,'Select a task in this conversation.')
        t=self.service.task(selected[0])
        require(t['offer']['return_target']==self.service.origin(),'Open the originating conversation.')
        return t

    def describe(self):
        if not self.tree.selection():self.detail.set('');return
        try:
            t=self.chosen();o=t['offer'];p=projection(t);last=t['events'][-1]
            overdue=now()>o['expected_by'] and not (p['result'] or p['stopped'])
            next_step=('Review conflicting returns in Evidence.' if p['conflict'] else
                       'Review requested scope change; a changed objective needs a new approval.' if p['plan_hold'] else
                       'Local waiting stopped. External cancellation unconfirmed.' if p['stopped'] else
                       'Delivered in the original conversation.' if p['delivery'] else
                       'Deliver the validated return.' if p['result'] else
                       'JARVIS collects the Architecture reply automatically.' if o['route'].get('adapter')=='architecture-shared-inbox' and p['exported'] else
                       'Awaiting manual return. No remote status channel.' if p['exported'] else
                       'Inspect the existing outbox before further action.')
            self.detail.set(f"{o['objective'][:144]} · {o['task_id']}\nWork: {p['work']} · Communication: {p['communication']} · "
                            f"Evidence: {p['evidence']} · Last: {last['kind']} ({last['source']}, {last['at'][:19]} UTC)\n"
                            +('Overdue. ' if overdue else '')+next_step)
        except (ValueError,RuntimeError) as exc:self.detail.set(str(exc))

    def grant(self):
        self.service.grant(self.category.get(),self.mode.get(),int(self.uses.get()))
        self.terms()

    def revoke(self):
        self.service.revoke(self.category.get(),self.mode.get())
        self.terms()

    def create(self):
        objective=self.objective.get('1.0','end-1c').strip()
        key=self.draft_id
        t=self.service.reserve(key,self.service.origin(),self.category.get(),self.mode.get(),objective)
        require(t,self.service.get('denial',key)['reason'] if not t else '')
        self.draft_id=uid()
        self.objective.delete('1.0','end')
        try:
            folder=self.service.export(key)
            self.notice.set('Prepared locally. Give request.json and return-template.json to the specialist. '+str(folder))
        finally:self.refresh(key)

    def folder(self):
        t=self.chosen()
        path=directory(self.service.folder(t))
        require(path.is_dir(),'The exported directory is unavailable. Inspect retained evidence.')
        os.startfile(str(path))

    def reconcile(self):
        key=self.chosen()['offer']['task_id']
        self.service.export(key,reconcile=True)
        self.refresh(key)
        self.notice.set('The existing request matches its committed outbox. No files were sent.')

    def mark(self,kind):
        key=self.chosen()['offer']['task_id']
        self.service.action(key,kind);self.refresh(key)

    def choose(self):
        t=self.chosen()
        path=filedialog.askopenfilename(parent=self.app.root,title='Select the completed delegation return',
                                        initialdir=self.service.folder(t),filetypes=[('JSON reply','*.json')])
        if path:self.receive(t['offer']['task_id'],Path(path))

    def receive(self,key,path):
        with VerifiedFile(path) as source:
            raw=source.stream.read(LIMIT+1);source.check()
        outcome=self.service.accept(key,raw)
        if outcome in ('validated','duplicate'):
            p=projection(self.service.task(key))
            if p['result'] and not (p['stopped'] or p['conflict'] or p['plan_hold']):
                self.service.deliver(key)
        self.refresh(key);self.app.render()
        t=self.service.task(key)
        if (outcome in ('validated','duplicate') and t['offer']['origin']['session']==self.app.session
                and t['offer']['return_target']==self.service.origin()):
            self.app.show_page('Command');self.app.render()
        self.notice.set(outcome);self.app.status.set('Task delegation · '+outcome)
        return outcome

    def deliver(self):
        key=self.chosen()['offer']['task_id']
        require(self.service.deliver(key),'Original conversation is unavailable; delivery remains pending.')
        self.refresh(key);self.app.show_page('Command');self.app.render()

    def evidence(self):
        from tkinter.scrolledtext import ScrolledText
        import json
        t=self.chosen()
        if self.viewer and self.viewer.winfo_exists():self.viewer.destroy()
        win=self.viewer=tk.Toplevel(self.app.root);win.title('Delegation evidence')
        view=ScrolledText(win,width=92,height=26,wrap='word');view.pack(fill='both',expand=True)
        view.insert('end',json.dumps(t,indent=2,ensure_ascii=False))
        for e in t['events']:
            digest=e['data'].get('raw_digest') or (e['data'].get('digest') if e['kind'] in
                   ('QUARANTINE','CONFLICT','LATE','SUMMARY_MISSING') else None)
            if digest:
                view.insert('end','\n\n'+e['kind']+' · '+digest+'\n'+self.service.source(t,digest).decode('utf-8','replace'))
        view.configure(state='disabled')
