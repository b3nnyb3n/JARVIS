"""Explicit policy proposal/review and receipt-based copy visibility."""
import json
import tkinter as tk
from tkinter import ttk,messagebox
from tkinter.scrolledtext import ScrolledText
from .project_policy import Policies,rules,head,SWITCHES,known_copies
from .state import require
from .ui_actions import actions,copy_button,scrolled_body

LABELS=dict(task_context='Task objective and next action',reviewed_notes='Selected reviewed notes / excerpts',search_excerpts='Selected registered search excerpts')

class PolicyWorkbench:
    def build_project_rules(self,book):
        self.policies=Policies(self.store);self.policy_project=None;self.policy_head=None;self.policy_loaded_rules=None
        page=ttk.Frame(book,padding=10);book.add(page,text='Project rules');self.policy_page=page
        page=scrolled_body(page)
        self.policy_status=tk.StringVar(value='Select a project in Start here.')
        ttk.Label(page,textvariable=self.policy_status,wraplength=900).pack(fill='x')
        ttk.Label(page,text='Prepare rules, inspect them, then explicitly review the saved proposal. A new proposal suspends context preparation until reviewed. Historical records remain unchanged.',wraplength=900).pack(fill='x',pady=7)
        self.policy_switches={}
        for key in SWITCHES:
            var=tk.BooleanVar(value=False);self.policy_switches[key]=var
            ttk.Checkbutton(page,text=LABELS[key],variable=var).pack(anchor='w')
        ttk.Label(page,text='Always: public/synthetic only; preserve saved history, excerpts and receipts; unsent drafts stay in memory. No expiry, erasure, private access, model loading, capture or external execution is enabled.',wraplength=900).pack(fill='x',pady=7)
        row=ttk.Frame(page);row.pack(fill='x');ttk.Label(row,text='Reason for this revision (required)').pack(side='left')
        self.policy_reason=tk.StringVar();ttk.Entry(row,textvariable=self.policy_reason).pack(side='left',fill='x',expand=True)
        actions(page,self,[('1. Preview proposal',self.preview_policy),('2. Save proposal',self.propose_policy),('3. Review exact saved proposal',self.review_policy)])
        self.policy_view=ScrolledText(page,height=12,wrap='word',state='disabled');self.policy_view.pack(fill='both',expand=True)
        copy_button(page,self,'Copy displayed rules / report',lambda:self.policy_view.get('1.0','end-1c'))
        actions(page,self,[('Refresh saved rules',self.refresh_policy),('Inspect known copies',self.inspect_policy_copies)],title='Saved records and inspection')
        ttk.Label(page,text='These controls govern new project context preparation. They do not classify arbitrary pasted text or purge an existing draft. Copy totals remain unknown where no receipt exists.',wraplength=900).pack(fill='x',pady=5)
        page.bind('<Configure>',lambda event:self.wrap_work_labels(page,max(200,event.width-30)))
        book.bind('<<NotebookTabChanged>>',lambda _:self.project_action(self.refresh_policy) if book.select()==str(self.policy_page) else None,add='+')

    def policy_form(self):return rules(**{k:v.get() for k,v in self.policy_switches.items()})
    def _policy_scope(self):
        require(self.selected_project is not None and self.selected_project==self.policy_project,'Select a project and refresh its rules.')
        require(head(self.policies.get(self.selected_project))==self.policy_head,'Policy changed; refresh before editing or reviewing.')
        return self.selected_project
    def refresh_policy(self):
        self.policy_project=self.selected_project;self.policy_reason.set('')
        if self.selected_project is None:
            self.policy_head=None;self.policy_loaded_rules=None;self.policy_status.set('Select a project in Start here.')
            self._show(self.policy_view,'No project selected.');return
        d=self.policies.describe(self.selected_project);self.policy_head=d['binding'];self.policy_loaded_rules=d['rules']
        for k,v in self.policy_switches.items():v.set((d['rules'] or rules())[k])
        self.policy_status.set(self.projects.get(self.selected_project)['name']+' — '+d['status']+(' / context preparation blocked' if d['status']!='reviewed' else ' / selected context rules enforced'))
        self._show(self.policy_view,self.policy_text(d))
    def policy_text(self,d):
        lines=['Project: '+self.projects.get(d['project_id'])['name'],'State: '+d['status'],'Binding: '+str(d['binding']),'']
        if d['rules']:
            lines += [('Allow: ' if d['rules'][k] else 'Exclude: ')+LABELS[k] for k in SWITCHES]
        lines+=['','Saved history and evidence are retained without expiry. No deletion or execution authority.',d['limitations'],'','Retained decisions:']
        lines += [str(e['seq'])+' · '+e['kind']+' · '+e['at']+' · '+e['reason'] for e in d['history']]
        return '\n'.join(lines)
    def preview_policy(self):
        project=self._policy_scope();d=self.policies.describe(project);d.update(status='unsaved proposal',rules=self.policy_form())
        self._show(self.policy_view,self.policy_text(d));self.status.set('Proposal preview only. Saved policy and context eligibility unchanged.')
    def propose_policy(self):
        project=self._policy_scope();self.policies.propose(project,self.policy_head,self.policy_form(),self.policy_reason.get())
        self.refresh_policy();self.status.set('Proposal saved; project context is blocked until this exact proposal is reviewed.')
    def review_policy(self):
        project=self._policy_scope();require(self.policy_form()==self.policy_loaded_rules,'Controls differ from saved proposal. Save a new proposal or refresh.')
        d=self.policies.describe(project);require(d['status']=='proposed','Save a proposal before reviewing.')
        if not messagebox.askyesno('Review project rules',self.policy_text(d)+'\n\nRecord your review of these exact rules?',parent=self.root):return
        self.policies.review(project,self.policy_head,self.policy_loaded_rules);self.refresh_policy()
        self.status.set('Exact policy reviewed. Selected context controls apply; all live-operation holds remain.')
    def inspect_policy_copies(self):
        self._policy_scope();data=known_copies(self.store,self.selected_project)
        lines=['Project: '+self.projects.get(self.selected_project)['name'],f"Recorded stage/export/attempt entries: {data['recorded_entries']}",'Total copies: unknown',data['unknown'],data['retention'],'','Existing receipt details (no payload text):']
        lines += [json.dumps(row,ensure_ascii=False) for row in data['entries']]
        self._show(self.policy_view,'\n'.join(lines));self.status.set('Existing receipts inspected. No file scan, copy, deletion or delivery performed.')
