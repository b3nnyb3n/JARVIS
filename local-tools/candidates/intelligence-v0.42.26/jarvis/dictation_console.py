"""Explicit metadata/fixture selection for the existing unsent draft review."""
import tkinter as tk
from tkinter import ttk
from .dictation_readiness import DictationReadiness, synthetic_observation
from .dictation_observer import observe
from .synthetic_voice import SyntheticVoice
from .voice_io import VoiceIO
from .state import require
from .ui_actions import actions

class DictationWorkbench:
    def build_dictation_readiness(self,page):
        self.dictation_readiness=DictationReadiness();self.dictation_job=None
        self.dictation_engine=(self.voiceio if self._voice_is_synthetic() else
            VoiceIO(lane=self.store.lane,synthetic=SyntheticVoice(),defer_release=True))
        self.dictation_status=tk.StringVar()
        ttk.Label(page,text='Dictation input — synthetic testing only',font=('',11,'bold')).pack(anchor='w')
        actions(page,self,[('Check microphone and recognizer metadata',self.refresh_dictation_readiness),
                           ('Use synthetic input fixture',self.use_synthetic_dictation)])
        ttk.Label(page,text='Microphone (explicit selection; no default input)').pack(anchor='w')
        self.dictation_microphone=ttk.Combobox(page,state='readonly');self.dictation_microphone.pack(fill='x')
        ttk.Label(page,text='Recognizer (explicit selection)').pack(anchor='w')
        self.dictation_recognizer=ttk.Combobox(page,state='readonly');self.dictation_recognizer.pack(fill='x')
        for widget in (self.dictation_microphone,self.dictation_recognizer):
            widget.bind('<<ComboboxSelected>>',self.select_dictation_readiness)
        ttk.Label(page,textvariable=self.dictation_status,wraplength=1000).pack(fill='x',pady=4)
        self._render_dictation_readiness()

    def _invalidate_dictation(self):
        self.voice_listen_review=None;self.voice_pending=None;self.voice_draft_review=None
        if self.voice_operation and self.voice_operation['kind']=='listen':self.voice_operation['engine'].stop()
        if hasattr(self,'voice_editor'):
            self.voice_editor.delete('1.0','end');self._show(self.voice_draft_view,'')

    def _render_dictation_readiness(self):
        r=self.dictation_readiness.report()
        text=('Synthetic fixture ready. No microphone or recognizer will run.' if r['synthetic_ready'] else ' '.join(r['reasons']))
        self.dictation_status.set(text+' Capture is held. Returned text must be reviewed; accepting only changes the unsent draft.')

    def _apply_dictation_observation(self,observation):
        self._invalidate_dictation()
        for widget in (self.dictation_microphone,self.dictation_recognizer):widget.set('');widget.configure(values=())
        try:
            self.dictation_readiness.observe(observation)
            for key,widget in (('microphones',self.dictation_microphone),('recognizers',self.dictation_recognizer)):
                widget.configure(values=tuple(r['name']+' | '+r['id']+(' | '+r['culture'] if key=='recognizers' else '') for r in observation[key]))
        finally:self._render_dictation_readiness()
        self.status.set('Input metadata updated; selections require review. No audio captured or request sent.')

    def use_synthetic_dictation(self):
        require(not self.busy and self.project_job is None,'Wait for the current operation to finish')
        self._apply_dictation_observation(synthetic_observation())
        self.status.set('Synthetic fixture loaded. Select both identities; no audio device was queried or opened.')

    def refresh_dictation_readiness(self):
        require(not self.busy and self.project_job is None,'Wait for the current operation to finish')
        self._invalidate_dictation();self.dictation_readiness.clear()
        for widget in (self.dictation_microphone,self.dictation_recognizer):widget.set('');widget.configure(values=())
        self._render_dictation_readiness()
        self.start_project_job(observe,self._apply_dictation_observation,discardable=True)
        self.dictation_job=self.project_job[0]
        self.status.set('Reading microphone and installed-recognizer metadata only. No audio stream or recognition engine is opened.')

    def select_dictation_readiness(self,event=None):
        self._invalidate_dictation();o=self.dictation_readiness.observation
        selections=[]
        for key,widget in (('microphones',self.dictation_microphone),('recognizers',self.dictation_recognizer)):
            index=widget.current();selections.append(o[key][index]['id'] if o and 0<=index<len(o[key]) else None)
        try:self.dictation_readiness.select(*selections)
        finally:self._render_dictation_readiness()

    def _verify_dictation_pending(self,pending):
        self.dictation_readiness.verify(pending['dictation_binding'])
