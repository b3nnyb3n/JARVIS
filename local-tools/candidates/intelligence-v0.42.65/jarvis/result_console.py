"""Explicit answer excerpt -> unreviewed note -> existing user review."""
import json
from tkinter import ttk
from tkinter.scrolledtext import ScrolledText
from .state import require,canon
from .derived_notes import DerivedNotes,NOTICE
from .ui_actions import actions,scrolled_body,copy_button

class ResultWorkbench:
    def build_result_reuse(self,book):
        self.derived_notes=DerivedNotes(self.store);self.result_loaded=None;self.result_proposal=None
        host=ttk.Frame(book,padding=8);book.add(host,text='Reuse answer');page=scrolled_body(host)
        ttk.Label(page,text='Select a retained request in Intelligence request, then load its completed public answer here. '+NOTICE,wraplength=1000).pack(fill='x')
        self.result_load_actions=actions(page,self,[('1. Load selected completed answer',self.load_result_answer)])
        self.result_answer=ScrolledText(page,height=8,wrap='word',state='disabled',exportselection=False);self.result_answer.pack(fill='x',pady=5)
        ttk.Label(page,text='Select the exact excerpt in the answer above. The original question is not imported.').pack(anchor='w')
        self.result_preview_actions=actions(page,self,[('Select whole answer',self.select_whole_result),('2. Preview selected excerpt',self.preview_result_note)])
        self.result_note_view=ScrolledText(page,height=12,wrap='word',state='disabled');self.result_note_view.pack(fill='both',expand=True,pady=5)
        self.result_save_actions=actions(page,self,[('3. Save unreviewed note',self.save_result_note)])
        self.result_copy=copy_button(page,self,'Copy result provenance summary',self.result_provenance_summary)
        ttk.Label(page,text='Saving opens Project resume. Use Review selected there, then explicitly select the note in a fresh context preview. No automatic prompt inclusion, dispatch or task completion.',wraplength=1000).pack(fill='x')
    def load_result_answer(self):
        self.result_loaded=None;self.result_proposal=None
        self._show(self.result_answer,'');self._show(self.result_note_view,'')
        i=self.intelligence_saved.current();require(i>=0,'Choose a retained intelligence request first')
        key=self.intelligence_keys[i];p=self.intelligence.get(key)
        require(p['session']==self.session and p['project_id']==self.selected_project,'Select the original result conversation and project')
        self.result_loaded=self.derived_notes.answer(self.selected_project,key)
        self.result_loaded_scope=(self.selected_project,self.session,key)
        self._show(self.result_answer,self.result_loaded['answer']);self.open_work_tab('Reuse answer')
        self.status.set('Completed public answer loaded for exact selection. No note created or reviewed.')
    def _result_scope(self):
        require(self.result_loaded is not None,'Load a completed public answer first')
        i=self.intelligence_saved.current();require(i>=0,'Select the original retained request')
        require(self.result_loaded_scope==(self.selected_project,self.session,self.intelligence_keys[i]),'Project/conversation/request changed; load again')
    def select_whole_result(self):
        self._result_scope();self.result_answer.tag_add('sel','1.0','end-1c');self.result_answer.focus_set()
    def preview_result_note(self):
        self.result_proposal=None;self._show(self.result_note_view,'');self._result_scope()
        spans=self.result_answer.tag_ranges('sel');require(len(spans)==2,'Select an exact answer excerpt')
        # Python character offsets match the stored Unicode answer, including emoji.
        start=len(self.result_answer.get('1.0',spans[0]));end=len(self.result_answer.get('1.0',spans[1]))
        self.result_proposal=self.derived_notes.preview(self.selected_project,self.result_loaded['preparation_id'],start,end,self.result_loaded['answer_sha256'])
        self._show(self.result_note_view,'UNREVIEWED DERIVED NOTE PROPOSAL\n'+json.dumps(self.result_proposal.data,ensure_ascii=False,indent=2))
        self.status.set('Inspect the exact excerpt and provenance. Saving does not review or select it for future context.')
    def save_result_note(self):
        self._result_scope();require(self.result_proposal is not None,'Preview the selected excerpt first')
        d=self.derived_notes.save(self.result_proposal);self.result_proposal=None
        self.refresh_resume();self.resume_records.selection_set(d['id']);self.show_resume();self.open_work_tab('Project resume')
        self.status.set('Derived note saved, awaiting Review selected. Original answer and task history retained unchanged.')
    def result_provenance_summary(self):
        self._result_scope();a=self.derived_notes.answer(self.selected_project,self.result_loaded['preparation_id'])
        return canon({k:v for k,v in a.items() if k!='answer'})
