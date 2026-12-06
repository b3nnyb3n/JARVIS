"""Opt-in synthetic operator composition of existing Voice review and DurableVoice.

No launcher enables this profile. A disposable review harness supplies synthetic
approval fixtures; this module never issues approvals or admits native capture.
"""
import json,threading
from tkinter import ttk
from .state import require,canon,GateError
from .dictation_readiness import synthetic_observation
from .ui_actions import actions

class SelectionSnapshot:
    """Owner publishes immutable snapshots; workers never access Tk or SQLite."""
    def __init__(self):self.owner=threading.get_ident();self.lock=threading.Lock();self.wire=None
    def publish(self,value):
        require(threading.get_ident()==self.owner,'Selection publication belongs to UI owner')
        wire=None if value is None else canon(value)
        with self.lock:self.wire=wire
    def read(self,plan):
        with self.lock:wire=self.wire
        require(wire is not None,'Current input/draft selection unavailable')
        return json.loads(wire)

class DurableDictationWorkbench:
    """Mixin for an explicit disposable synthetic walkthrough, not an enable switch."""
    def install_durable_walkthrough(self,authority_reader,package_observer):
        require(not self.busy and self.store.lane.current is None,'Operation active')
        require(self.store.path.resolve().is_relative_to((self.release/'review-sandboxes').resolve()),'Walkthrough requires disposable review Store')
        self.durable_profile=True;self.input_snapshot=SelectionSnapshot();self.durable_plan=None;self.durable_review=None;self.durable_active=None
        self.walkthrough_authority=authority_reader;self.walkthrough_package=package_observer
        self.durable_voice.selection_observer=self.input_snapshot.read
        self.durable_voice.package_observer=package_observer
        self.voice_intro.configure(text='Synthetic durable dictation walkthrough. No microphone, recognizer or model runs. Review the exact input and draft, approve one simulation, then dispatch it once.')
        buttons=self.voice_listen_actions.winfo_children()
        buttons[0].configure(text='1. Preview exact simulation');buttons[1].configure(text='2. Approve reviewed simulation')
        self.durable_dispatch=ttk.Button(self.voice_listen_actions,text='3. Dispatch approved simulation',command=lambda:self._durable_action(self.dispatch_durable_dictation))
        self.durable_dispatch.grid(row=0,column=2,sticky='ew',padx=2,pady=2);self.voice_listen_actions.columnconfigure(2,weight=1)
        self.durable_retry=ttk.Button(self.voice_listen_actions,text='Retry receipt storage only',command=lambda:self._durable_action(self.retry_durable_commit))
        self.durable_retry.grid(row=1,column=0,columnspan=3,sticky='ew')
        self.voice_draft_instructions.configure(text='After the recorded simulation returns, edit its transcript, preview the complete unsent draft, then accept. Approval and dispatch do not send a model request.')
        self.prompt.bind('<<Modified>>',self._durable_draft_changed,add='+');self.prompt.edit_modified(False)
    def _durable_action(self,fn):
        try:return fn()
        except Exception as e:
            self.status.set(str(e) if isinstance(e,GateError) else 'Receipt storage or review failed; retain this operation and inspect. No replay.');return False
    def _durable_draft_changed(self,event=None):
        if not self.prompt.edit_modified():return
        self.prompt.edit_modified(False)
        self._publish_input(quiet=True)
        if self.durable_plan is not None:
            self.durable_plan=None;self.durable_review=None;self.voice_listen_review=None
            self._show(self.voice_draft_view,'Original draft changed. Preview the exact simulation again before approval.')
        if self.durable_voice.job:
            self.durable_voice.cancel()
            if self.durable_voice.job is None:self._finish_durable_ui(None)
        self.voice_draft_review=None
    def _publish_input(self,quiet=False):
        try:
            self.dictation_readiness.binding();o=self.dictation_readiness.observation
            r=next(r for r in o['recognizers'] if r['id']==self.dictation_readiness.recognizer)
            selected=dict(scope=self._voice_scope(),input_binding=dict(endpoint=self.dictation_readiness.microphone,recognizer=r['id'],culture=r['culture']))
            self.input_snapshot.publish(selected);return selected
        except Exception:
            self.input_snapshot.publish(None)
            if not quiet:raise
    def use_synthetic_dictation(self):
        if not getattr(self,'durable_profile',False):return super().use_synthetic_dictation()
        require(not self.busy,'Operation active');o=synthetic_observation()
        o['microphones'][0]['id']='{0.0.1.00000000}.{11111111-1111-1111-1111-111111111111}'
        o['recognizers'][0]['id']='SYNTHETIC-RECOGNIZER'
        self._apply_dictation_observation(o)
    def _invalidate_dictation(self):
        if getattr(self,'durable_profile',False):
            self.input_snapshot.publish(None);self.durable_plan=None;self.durable_review=None
            if self.durable_voice.job:
                self.durable_voice.cancel()
                if self.durable_voice.job is None:self._finish_durable_ui(None)
            self.durable_voice.discard_draft()
        super()._invalidate_dictation()
    def select_dictation_readiness(self,event=None):
        super().select_dictation_readiness(event)
        if getattr(self,'durable_profile',False):self._publish_input(quiet=True)
    def preview_voice_listen(self):
        if not getattr(self,'durable_profile',False):return super().preview_voice_listen()
        require(not self.busy and self.durable_voice.draft_pending is None,'Finish or discard the previous operation')
        selected=self._publish_input();self.durable_plan=None;self.durable_review=None
        p=self.durable_voice.prepare('listen',selected['scope'],self.walkthrough_package(self.release),mode='synthetic',input_binding=selected['input_binding'])
        self.durable_plan=p;self.durable_review=canon(selected);self.voice_listen_review=p
        scope={k:v for k,v in selected['scope'].items() if k!='draft'}
        self._show(self.voice_draft_view,'EXACT ORIGINAL UNSENT DRAFT — SYNTHETIC REVIEW\n'+selected['scope']['draft']+'\nEND ORIGINAL DRAFT\n\nREVIEWED INPUT AND SCOPE\n'+json.dumps(dict(input_binding=selected['input_binding'],scope=scope,plan=p),indent=2))
        self.status.set('Exact synthetic input and unsent draft reviewed. No approval consumed or worker dispatched.')
    def receive_synthetic_transcript(self):
        if not getattr(self,'durable_profile',False):return super().receive_synthetic_transcript()
        require(not self.busy and self.durable_plan is not None,'Preview the exact simulation first')
        p=self.durable_plan;require(p['payload']['mode']=='synthetic','Native capture remains held')
        selected=self._publish_input();require(canon(selected)==self.durable_review,'Input or original draft changed; preview again')
        authority=self.walkthrough_authority(p)
        self.durable_voice.reserve(p,selected['scope'],authority);self.durable_active=p['id'];self.durable_plan=None;self.durable_review=None
        self.set_busy(True);self.phase_set('LISTENING')
        self.status.set('One synthetic approval reserved. Dispatch once or Stop. No worker has run.')
    def dispatch_durable_dictation(self):
        require(self.durable_active is not None and self.durable_voice.job is not None,'No reserved synthetic operation')
        require(self.durable_voice.job['plan']['payload']['mode']=='synthetic','Native capture remains held')
        self._publish_input(quiet=True)
        try:self.durable_voice.dispatch()
        except Exception:
            if self.durable_voice.job is None:self._finish_durable_ui(None)
            raise
        operation=self.durable_active
        try:self.worker('review_voice',lambda:dict(durable_operation=operation,returned=self.durable_voice.execute(operation)))
        except Exception:
            result=self.durable_voice.startup_failed(operation)
            if result:self._finish_durable_ui(result)
            else:self.status.set('Worker startup uncertain; Stop requested. Ownership retained until its outcome or interrupted-dispatch recovery. No replay.')
            return
        self.status.set('Synthetic worker dispatched once. Waiting for its recorded result; draft unchanged.')
    def receive_voice_result(self,envelope,error):
        if not getattr(self,'durable_profile',False) or self.durable_active is None:return super().receive_voice_result(envelope,error)
        if not isinstance(envelope,dict) or envelope.get('durable_operation')!=self.durable_active:
            self.status.set('Unmatched worker return; ownership retained. Inspect before any further action.');return
        self._publish_input(quiet=True)
        self._durable_action(lambda:self._finish_durable_ui(self.durable_voice.commit(envelope['returned'])))
    def _finish_durable_ui(self,result):
        self.durable_active=None;self.voice_listen_review=None;self.set_busy(False);self.phase_set('READY / EXECUTION HELD')
        self.voice_pending=None;self.voice_draft_review=None;self.voice_editor.delete('1.0','end')
        if result and self.durable_voice.draft_pending:
            self.voice_pending=dict(ticket=result['receipt']['operation_id'],synthetic=True)
            self.voice_editor.insert('1.0',result['text'])
        if result:
            self._show(self.voice_draft_view,json.dumps(result['receipt'],indent=2))
            self.status.set('Recorded outcome: '+result['receipt']['outcome']+'. Transcript remains for explicit review only; nothing sent. No replay.')
    def retry_durable_commit(self):
        require(self.durable_active is not None,'No owned result awaiting persistence')
        self._publish_input(quiet=True);self._finish_durable_ui(self.durable_voice.commit_only())
    def preview_voice_draft(self):
        if not getattr(self,'durable_profile',False):return super().preview_voice_draft()
        self._publish_input();self.voice_draft_review=self.durable_voice.preview_draft(self.voice_editor.get('1.0','end-1c'))
        self._show(self.voice_draft_view,'EXACT UNSENT DRAFT — SYNTHETIC\n'+json.loads(self.voice_draft_review)['draft']['combined'])
    def accept_voice_draft(self):
        if not getattr(self,'durable_profile',False):return super().accept_voice_draft()
        self._publish_input();combined=self.durable_voice.accept_draft(self.voice_editor.get('1.0','end-1c'))
        self.prompt.delete('1.0','end');self.prompt.insert('1.0',combined)
        self.voice_pending=None;self.voice_draft_review=None;self.voice_editor.delete('1.0','end');self._show(self.voice_draft_view,'')
        self.update_context();self.show_page('Command');self.status.set('Reviewed transcript accepted into the unsent draft only. No request or task completion created.')
    def stop_voice(self):
        if not getattr(self,'durable_profile',False):return super().stop_voice()
        self.durable_plan=None;self.durable_review=None;self.voice_listen_review=None;self.voice_pending=None;self.voice_draft_review=None
        if self.durable_voice.job:
            self.durable_voice.cancel()
            if self.durable_voice.job is None:self._finish_durable_ui(None)
        self.durable_voice.discard_draft();self.voice_editor.delete('1.0','end');self._show(self.voice_draft_view,'Stopped/discarded. Original unsent draft unchanged; no replay.')
        self.status.set('Stop requested; an active worker keeps ownership until its result is recorded. No automatic retry.')
    def close(self):
        if getattr(self,'durable_profile',False):
            if self.durable_voice.job:self.stop_voice()
            else:self.durable_voice.discard_draft()
        super().close()
