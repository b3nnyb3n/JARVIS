"""Navigation over existing records; no workflow state, authorization or execution."""
import json
import tkinter as tk
from tkinter import ttk
from .state import require
from .tasks import current, head
from .intelligence import stage_record
from .context_preview import PREFIX as CONTEXT
from .ui_actions import copy_button
from .workflow_feedback import preparation_hold


class WorkflowWorkbench:
    def build_workflow_guide(self, parent):
        box=ttk.LabelFrame(parent,text='Continue your work',padding=8)
        box.pack(fill='x',pady=6)
        self.workflow_note=tk.StringVar(value='Choose a project below to begin.')
        ttk.Label(box,textvariable=self.workflow_note,wraplength=950).pack(fill='x')
        ttk.Label(box,text='Saved task').pack(anchor='w')
        self.workflow_task=ttk.Combobox(box,state='readonly')
        self.workflow_task.pack(fill='x')
        self.workflow_task.bind('<<ComboboxSelected>>',lambda _:self.project_action(self.workflow_select_task))
        self.workflow_next=ttk.Button(box,text='Choose a project',command=lambda:self.project_action(self.workflow_continue))
        self.workflow_next.pack(anchor='w',pady=4)
        ttk.Label(box,text='Saved preparations for this task — inspect or resume, without sending').pack(anchor='w')
        self.workflow_saved=ttk.Combobox(box,state='readonly');self.workflow_saved.pack(fill='x')
        ttk.Button(box,text='Open selected saved preparation',command=lambda:self.project_action(self.workflow_resume)).pack(anchor='w')
        copy_button(box,self,'Copy workflow summary',lambda:self.workflow_note.get())
        self.workflow_tasks=[];self.workflow_preparations=[]

    def refresh_workflow(self):
        if not hasattr(self,'workflow_note') or not hasattr(self,'intelligence'):return
        if self.busy or self.store.lane.current is not None:
            self.workflow_note.set('A local operation is still finishing. Wait for its result or discard it in its review screen. Saved work remains.')
            self.workflow_next.configure(text='Wait for current operation',state='disabled');return
        self.workflow_next.configure(state='normal')
        old=self.workflow_saved.current()
        keep=self.workflow_preparations[old]['id'] if 0<=old<len(self.workflow_preparations) else None
        self.workflow_tasks=[] if not self.selected_project else self.tasks.list(self.selected_project)
        self.workflow_task['values']=[current(t)['objective'][:90]+' | '+current(t)['state']+' | '+t['id'][:8] for t in self.workflow_tasks]
        index=next((i for i,t in enumerate(self.workflow_tasks) if t['id']==self.task_id),-1)
        if index>=0:self.workflow_task.current(index)
        else:self.workflow_task.set('')
        self.workflow_preparations=[]
        task=None if index<0 else self.workflow_tasks[index]
        if task:
            # Reuse the existing validated project catalogue; no source files read.
            linked={x['preparation']['id'] for x in self.work.inspect(task['id'])['links']}
            for p in self.work.preparations(self.selected_project):
                selected=stage_record(self.store.db,p['stage_id'])['preview']['selection']['snapshots']['task']
                if p['id'] in linked or (selected and selected['id']==task['id']):self.workflow_preparations.append(p)
        self.workflow_saved['values']=[p['created']+' | '+p['slot']+' | '+p['id'][:8] for p in self.workflow_preparations]
        index=next((i for i,p in enumerate(self.workflow_preparations) if p['id']==keep),-1)
        if index>=0:self.workflow_saved.current(index)
        elif self.workflow_preparations:self.workflow_saved.current(len(self.workflow_preparations)-1)
        else:self.workflow_saved.set('')
        self.workflow_action,self.workflow_detail=self.workflow_step(task)
        labels={'project':'Choose a project below','task':'Choose or create a task',
                'rules':'Review project rules','bind':'Connect this conversation to the project',
                'context':'Review task context','prepare':'Prepare the reviewed draft',
                'link':'Review the task/request link','outcome':'Inspect saved task outcomes',
                'route':'Choose a supported preparation model'}
        self.workflow_next.configure(text=labels[self.workflow_action])
        prefix='Project → task → context → preparation → resume\n'
        if task:prefix+='Task: '+current(task)['objective']+'\nNext action: '+current(task)['next_action']+'\n'
        self.workflow_note.set(prefix+self.workflow_detail+'\nSending is held: separate exact runtime and execution approval is required. 27B remains unloaded.')

    def workflow_step(self,task):
        if not self.selected_project:return 'project','Choose an existing project or create one below.'
        if not task:return 'task','Choose a saved task above, or enter a new objective and next action below.'
        policy=self.policies.describe(self.selected_project)
        if policy['status']!='reviewed':return 'rules','Project rules are '+policy['status']+'. Save and review the exact proposal before preparing new context. Saved requests remain inspectable.'
        if not policy['rules'].get('task_context'):return 'rules','Reviewed rules exclude the task objective and next action. Review a revised proposal to include them; nothing is changed automatically.'
        if self.projects.bound(self.session)!=self.selected_project:return 'bind','This conversation is not connected to the selected project. In Conversation context, choose “Use project in this conversation”.'
        rows=self.store.db.execute("SELECT value FROM settings WHERE key GLOB ? AND json_extract(value,'$.session')=?",(CONTEXT+'*',self.session)).fetchall()
        if len(rows)==1:
            record=json.loads(rows[0][0]);stage=stage_record(self.store.db,record['id'])
            selected=stage['preview']['selection']['snapshots']['task']
            if selected and selected['id']==task['id']:
                if head(selected)!=head(task) or stage['preview']['policy_binding']!=policy['binding']:
                    return 'context','The task or reviewed rules changed after this context was saved. Review and stage fresh context; earlier records remain available.'
                saved=self.intelligence.list(self.session)
                if saved:
                    links=self.work.inspect(task['id'])['links']
                    if any(x['preparation']['id']==saved[0]['id'] for x in links):
                        return 'outcome','A preparation is saved and linked. Inspect its authoritative outcome; preparation alone is not execution or task completion.'
                    return 'link','A preparation is saved. Review its association with this task and enter a link reason; no repeat preparation is needed.'
                if self.slot()==stage['preview']['model']['slot'] and self.prompt.get('1.0','end-1c')==stage['preview']['payload']:
                    held=preparation_hold(stage['preview']['model']['slot'])
                    if held:return 'route',held
                    return 'prepare','Reviewed context is in the current draft. Preview and retain the exact request next; current eligibility is checked there.'
                return 'context','The unsaved draft or selected model differs from the saved context. Review and stage fresh context; no draft is overwritten automatically.'
        return 'context','Select task context and any other material explicitly, preview it, then stage the reviewed draft. Nothing is included or sent automatically.'

    def workflow_select_task(self):
        i=self.workflow_task.current();require(0<=i<len(self.workflow_tasks),'Choose a saved task')
        key=self.workflow_tasks[i]['id'];d=self.tasks.get(key)
        require(d['project_id']==self.selected_project,'Project changed; refresh the task list')
        self.task_filter.set('all');self.task_search.set('');self.task_id=key
        self.refresh_tasks();self.refresh_workflow()

    def workflow_continue(self):
        self.refresh_workflow()
        if self.busy or self.store.lane.current is not None:return
        action=self.workflow_action
        if action=='project':self.start_project.focus_set()
        elif action=='task':self.open_work_tab(self.task_page)
        elif action=='rules':self.open_work_tab('Project rules');self.refresh_policy()
        elif action in ('bind','context'):self.open_task_context()
        elif action=='route':
            # Navigation only: do not replace the active or context model with a task preference.
            self.open_work_tab('Conversation context')
            self.context_note.set(self.workflow_detail)
        elif action=='prepare':self.open_intelligence_request()
        elif action=='link':
            records=self.intelligence.list(self.session)
            require(bool(records),'Saved preparation changed; refresh')
            self.open_intelligence_request();self.refresh_intelligence_requests(records[0]['id']);self.workflow_link_request()
        else:self.work_inspect();self.show_work_coordination()

    def workflow_resume(self):
        i=self.workflow_saved.current();require(0<=i<len(self.workflow_preparations),'Choose a saved preparation')
        saved=self.workflow_preparations[i];task=self._task()
        p=self.intelligence.get(saved['id'])
        require(p['project_id']==self.selected_project,'Project changed; refresh saved preparations')
        selected=stage_record(self.store.db,p['stage_id'])['preview']['selection']['snapshots']['task']
        linked=any(x['preparation']['id']==p['id'] for x in self.work.inspect(task['id'])['links'])
        require(linked or (selected and selected['id']==task['id']),'Task changed; refresh saved preparations')
        self.refresh_sessions(p['session'])  # Existing draft preservation; never inject historical text.
        self.open_intelligence_request();self.refresh_intelligence_requests(p['id']);self.inspect_intelligence_request()
        self.status.set('Saved preparation opened for inspection. Earlier task decisions may differ; nothing restored into the draft, authorized or sent.')

    def workflow_link_request(self):
        i=self.intelligence_saved.current();require(i>=0,'Choose a retained request first')
        p=self.intelligence.get(self.intelligence_keys[i])
        require(p['project_id']==self.selected_project and p['session']==self.session,'Project or conversation changed; reopen the saved preparation')
        selected=stage_record(self.store.db,p['stage_id'])['preview']['selection']['snapshots']['task']
        require(selected is not None,'This preparation has no selected task. Choose and review its association in Project tasks.')
        task=self.tasks.get(selected['id'])
        require(head(task)==head(selected),'Task changed since preparation. Inspect saved outcomes or prepare fresh context; no link was saved.')
        self.task_filter.set('all');self.task_search.set('');self.task_id=task['id'];self.refresh_tasks()
        self.work_choice.current(next(i for i,d in enumerate(self.work_choices) if d['id']==p['id']))
        self.work_reason.set('');self.work_review=None;self.show_work_coordination()
        self.status.set('Task and prepared request selected. Enter a reason, review the exact link, then save it. No link or task status changed yet.')
