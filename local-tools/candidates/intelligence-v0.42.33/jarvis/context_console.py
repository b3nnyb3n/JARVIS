"""Explicit unified context workflow; existing worker lane and conversation UI."""
import json
import tkinter as tk
from tkinter import ttk,messagebox
from tkinter.scrolledtext import ScrolledText
from .context_preview import ContextPreview,Selection
from .state import require,canon
from .multi import ALL_LABELS
from .tasks import current
from .ui_actions import actions,scrolled_body


class ContextWorkbench:
    def open_task_context(self):
        task=self._task();self.open_work_tab('Conversation context')
        self.context_task.set(True);self.context_model.set(current(task)['model'])
        if self.projects.bound(self.session)==self.selected_project:self.refresh_context_choices()
        else:
            self.context_preview=None;self.context_review_scope=None
            self.context_notes.delete(*self.context_notes.get_children());self.context_history.delete(*self.context_history.get_children())
            self.context_note.set('Next: choose “Use project in this conversation”, then Refresh available choices. No binding has been changed.')
            self._show(self.context_view,'Connect this conversation to the selected project before reviewing context.')
    def build_context(self,book):
        self.context_planner=ContextPreview(self.store);self.context_preview=None;self.context_review_scope=None;self.context_job=None
        host=ttk.Frame(book,padding=8);book.add(host,text='Conversation context');self.context_page=host
        page=scrolled_body(host)
        ttk.Label(page,text='Choose exact project context, preview it, then explicitly stage a new conversation. No prior conversation or source is included automatically in this staged context. This page never sends; live Conversation uses its separate admitted route.',wraplength=1000).pack(fill='x')
        self.context_note=tk.StringVar(value='Select and bind a public project conversation first. Refresh available choices below.')
        ttk.Label(page,textvariable=self.context_note,wraplength=1000).pack(fill='x',pady=5)
        actions(page,self,[('1. Use project in this conversation',self.bind_project),('2. Refresh available choices',self.refresh_context_choices)])
        row=ttk.Frame(page);row.pack(fill='x');ttk.Label(row,text='Model contract').pack(side='left')
        self.context_model=ttk.Combobox(row,values=list(ALL_LABELS),state='readonly',width=22);self.context_model.set('public-codex');self.context_model.pack(side='left')
        ttk.Label(row,text='27B context preparation is available; loading and inference remain held.').pack(side='left',padx=5)
        self.context_task=tk.BooleanVar(value=False);ttk.Checkbutton(page,text='Include objective and next action of the selected Project tasks task',variable=self.context_task).pack(anchor='w')
        ttk.Label(page,text='Select reviewed notes explicitly (linked task notes are not automatically included):').pack(anchor='w')
        self.context_notes=ttk.Treeview(page,columns=('status','text'),show='headings',selectmode='extended',height=4)
        self.context_notes.heading('status',text='Current review state');self.context_notes.heading('text',text='Note');self.context_notes.column('status',width=170,stretch=False);self.context_notes.pack(fill='x')
        self.context_hits=tk.BooleanVar(value=False);ttk.Checkbutton(page,text='Include explicitly selected search results from Projects & retrieval',variable=self.context_hits).pack(anchor='w',pady=5)
        ttk.Label(page,text='Select eligible completed turns from this conversation (quoted data; explicit history permission required):',wraplength=1000).pack(anchor='w')
        self.context_history=ttk.Treeview(page,columns=('status','text'),show='headings',selectmode='extended',height=4)
        self.context_history.heading('status',text='Eligibility / exclusion');self.context_history.heading('text',text='Historical question');self.context_history.column('status',width=330,stretch=False);self.context_history.pack(fill='x')
        actions(page,self,[('3. Preview exact context',self.preview_conversation_context)])
        self.context_view=ScrolledText(page,height=16,wrap='word',state='disabled');self.context_view.pack(fill='both',expand=True,pady=4)
        actions(page,self,[('4. Stage reviewed context in new conversation',self.stage_conversation_context)])
        ttk.Button(page,text='Discard preview / returned result',command=self.discard_context_preview).pack(anchor='w')
        ttk.Label(page,text='Preview is read-only. Staging retains its exact evidence in this Store and opens a new unsent draft. Existing drafts/history remain. Sources are checked again before staging; no live runtime is started.',wraplength=1000).pack(fill='x')
    def refresh_context_choices(self):
        self.context_preview=None;self.context_review_scope=None
        self.context_notes.delete(*self.context_notes.get_children());self.context_history.delete(*self.context_history.get_children())
        require(self.selected_project is not None,'Select a project first.')
        require(self.projects.bound(self.session)==self.selected_project,'Use project in this conversation, then refresh available choices.')
        for n in self.resume.list(self.selected_project):
            self.context_notes.insert('','end',iid=n['id'],values=(self.resume.status(n),n['text'][:100]))
        for row in self.context_planner.history_catalog(self.selected_project,self.session):
            self.context_history.insert('','end',iid=row['id'],values=(row['reason'] or 'Eligible if explicitly selected',row['summary']))
        self.context_note.set('Project '+self.projects.get(self.selected_project)['name']+' | conversation '+self.session+' | selected task '+str(self.task_id)+'. Unselected history is excluded.')
        self._show(self.context_view,'Choose items above, then Preview exact context. Nothing automatically selected or included.')
    def _context_choices(self):
        require(self.selected_project is not None,'Select a project first.')
        require(not self.context_task.get() or self.task_id is not None,'Select a task in Project tasks first.')
        hits=[self.hits[i] for i in self.hit_list.curselection()] if self.context_hits.get() else []
        require(not self.context_hits.get() or hits,'Select search results in Projects & retrieval first.')
        return dict(project=self.selected_project,session=self.session,slot=self.context_model.get(),task_id=self.task_id if self.context_task.get() else None,
                    note_ids=list(self.context_notes.selection()),hits=hits,history_ids=list(self.context_history.selection()))
    def _context_scope(self):
        return canon(dict(choices=self._context_choices(),current_brain=self.slot(),current_draft=self.prompt.get('1.0','end-1c')))
    def preview_conversation_context(self):
        self.context_preview=None;self.context_review_scope=None
        selection=self.context_planner.select(**self._context_choices());scope=self._context_scope()
        def done(observed):
            require(scope==self._context_scope(),'Project/session/model/selections/draft changed; preview again.')
            preview=self.context_planner.finish(selection,observed);self.context_preview=preview;self.context_review_scope=scope
            d=preview.data;metadata={k:v for k,v in d.items() if k not in ('payload','selection')}
            metadata['selection_identities']=d['selection']['choices']
            self._show(self.context_view,'EXACT DRAFT\n\n'+d['payload']+'\n\nREVIEW DETAILS / EXCLUSIONS\n'+json.dumps(metadata,ensure_ascii=False,indent=2))
            self.status.set(f"Context preview: {d['bytes']}/1400 UTF-8 bytes; {d['wire_bytes']} compiled wire bytes. Read only; execution held.")
        self.start_project_job(lambda:self.context_planner.observe(selection),done,discardable=True)
        self.context_job=self.project_job[0]
    def stage_conversation_context(self):
        preview=self.context_preview;scope=self.context_review_scope
        require(preview is not None and scope==self._context_scope(),'Preview the exact current selection before staging.')
        self.context_planner.recheck(Selection(canon(preview.data['selection'])))
        d=preview.data
        if not messagebox.askyesno('Stage exact reviewed context',f"Retain {d['bytes']} exact UTF-8 bytes in a new project conversation?\nSHA256 {d['sha256']}\nNo inference or execution. Existing drafts remain.",parent=self.root):return
        self.context_preview=None;self.context_review_scope=None # Duplicate clicks cannot reuse an in-flight preview.
        selection=Selection(canon(d['selection']))
        def done(observed):
            require(scope==self._context_scope(),'Project/session/model/selections/draft changed before commitment; preview again.')
            record=self.context_planner.stage(preview,observed)
            self.refresh_sessions(record['session']);self.choose_brain(d['model']['slot'])
            self.prompt.delete('1.0','end');self.prompt.insert('1.0',d['payload']);self.update_context();self.open_intelligence_request()
            self.status.set('Context staged as an unsent draft. Next: Preview current staged draft, then Retain exact prepared request. Nothing sent.')
        self.start_project_job(lambda:self.context_planner.observe(selection),done,discardable=True)
        self.context_job=self.project_job[0]
    def discard_context_preview(self):
        self.context_preview=None;self.context_review_scope=None
        if self.project_job and self.project_job[0]==self.context_job:self.discard_project_result()
        self._show(self.context_view,'Preview discarded. Existing drafts/history remain; no stage created from a discarded result.')
        self.status.set('Returned result will be discarded if work is pending. Source reads may finish; no operation was cancelled.')
