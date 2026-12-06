"""Task/request coordination in the existing task workflow."""
import json
import tkinter as tk
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText
from .state import require,GateError
from .tasks import head
from .work_coordination import WorkCoordination
from .intelligence import inspect_request
from .ui_actions import actions,copy_button
from .workflow_feedback import task_status

class WorkConsole:
    def build_work_coordination(self,page):
        self.work=WorkCoordination(self.store);self.work_review=None;self.work_choices=[]
        box=ttk.LabelFrame(page,text='Link prepared intelligence to this task decision',padding=4);box.pack(fill='x',pady=4);self.work_box=box
        ttk.Label(box,text='After preparing intelligence, return here. Linking records evidence only. Run approval and task completion remain separate.',wraplength=1000).pack(anchor='w')
        self.work_feedback=tk.StringVar(value='No link reviewed here yet. Choose a saved preparation, enter a reason, then review and save.')
        ttk.Label(box,textvariable=self.work_feedback,wraplength=1000).pack(fill='x',pady=4)
        self.work_choice=ttk.Combobox(box,state='readonly');self.work_choice.pack(fill='x')
        self.work_reason=tk.StringVar();row=ttk.Frame(box);row.pack(fill='x')
        ttk.Label(row,text='Link reason').pack(side='left');ttk.Entry(row,textvariable=self.work_reason).pack(side='left',fill='x',expand=True)
        self.work_actions=actions(box,self,[('1 Refresh prepared requests',self.work_refresh),('2 Review exact link',self.work_preview),('3 Save reviewed link',self.work_save),('4 Inspect authoritative outcomes',self.work_inspect)])
        # This read-only owner-thread action remains available during a worker.
        self.work_actions.winfo_children()[-1].configure(command=self.work_read)
        self.work_view=ScrolledText(box,height=7,state='disabled',wrap='word');self.work_view.pack(fill='x')
        self.work_copy=copy_button(box,self,'Copy coordination summary (metadata)',self.work_summary)
        copy_button(box,self,'Copy task saved / outcome status',lambda:self.work_feedback.get())
    def show_work_coordination(self):
        self.open_work_tab(self.task_page)
        self.root.update_idletasks()
        body=self.work_box.master;canvas=body.master
        if isinstance(canvas,tk.Canvas):
            canvas.yview_moveto(max(0,(self.work_box.winfo_y()-4)/max(1,body.winfo_height())))
        self.work_choice.focus_set()
    def work_refresh(self):
        self.work_review=None
        self.work_feedback.set('Choose a saved request and enter a reason to review a link. No new link has been saved by refreshing.')
        self.work_choices=[] if not self.selected_project else self.work.preparations(self.selected_project)
        self.work_choice['values']=[d['id']+' | '+d['slot'] for d in self.work_choices];self.work_choice.set('')
    def _work_selection(self):
        d=self._task();i=self.work_choice.current();require(0<=i<len(self.work_choices),'Select a retained prepared request')
        return d,self.work_choices[i]['id'],self.work_reason.get()
    def work_preview(self):
        d,key,reason=self._work_selection();outcome=inspect_request(self.store,key)
        require(outcome['preparation']['project_id']==d['project_id'],'Prepared request belongs to another project')
        require(bool(reason.strip()),'Enter a reason for this evidence link')
        self.work_review=(d['id'],head(d),key,reason)
        self.work_feedback.set('Link preview only — not saved. Next: Save reviewed link. This associates evidence with the task; it does not send a request or complete the task.')
        self._show(self.work_view,json.dumps(dict(task_id=d['id'],task_decision=head(d),reason=reason,outcome=outcome,
            notice='Review exact task decision and preparation below. Save records an evidence association only; task state and execution authority stay unchanged.'),indent=2))
    def work_save(self):
        d,key,reason=self._work_selection();expected=(d['id'],head(d),key,reason)
        require(self.work_review==expected,'Review the exact current task, prepared request and reason first')
        self.work.link(*expected);self.work_review=None;self.work_reason.set('');self.refresh_tasks();self.work_inspect()
        self.status.set('Task decision linked to retained preparation. No execution or task completion recorded.')
    def work_inspect(self):
        d=self._task();report=self.work.inspect(d['id'])
        self.work_feedback.set(task_status(report))
        self._show(self.work_view,json.dumps(report,indent=2,ensure_ascii=False))
    def work_read(self):
        try:self.work_inspect()
        except GateError as e:self.status.set(str(e))
    def work_summary(self):
        d=self._task();v=self.work.inspect(d['id'])
        return json.dumps(dict(task_id=v['task_id'],project_id=v['project_id'],current_task_head=v['current_task_head'],recorded_task_state=v['recorded_task_state'],
            links=[dict(id=x['link']['id'],binding=x['link']['binding'],task_head=x['link']['task_head'],preparation_id=x['link']['preparation_id'],preparation_binding=x['link']['preparation_binding'],
                        status=x['status'],request_id=None if x['request'] is None else x['request']['id'],request_binding=None if x['request'] is None else x['request']['binding']) for x in v['links']],
            notice='Coordination metadata only. No prompt, answer, source excerpt or link reason is copied. No delivery or execution authority.'),indent=2)
