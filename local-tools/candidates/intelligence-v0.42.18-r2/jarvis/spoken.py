"""Owner-authorized on-demand conversation, using the retained Store and adapters.

No microphone or provider is entered on launch. Talk is one bounded capture and
one request to the explicitly selected model. All replies use ConversationService.
"""
import ctypes as c
import hashlib,json,os,threading,time
from pathlib import Path
from tkinter import ttk
from .composition import Activation,prepare,read_document,package_identity,compose
from .candidate import CandidateConsole,IntegratedConsole
from .conversation import ConversationService
from .experience import Experience
from .multi import ACCOUNT
from . import VERSION

SPOKEN_PROVIDERS=('public-qwen4','public-codex-sol','public-gemini')
MODEL_NAMES={'public-qwen4':'Qwen','public-codex-sol':'GPT-6.2 Sol','public-gemini':'Gemini'}
from .on_demand_voice import OnDemandVoice,proposal
from .state import require,GateError,canon,fingerprint,now
from .dictation_observer import capture_metadata
from .endpoint_observer import GUID,_hr,_method,inspect_endpoint

REQUEST_HASH='cf22a59743d795901f524d619b7cea117f8f514a765c37f71df4804d0f8c2235'

class SpokenActivation(Activation):
    """Current user authority, recorded separately from historical acceptance.

    The permit is revocable. One process may use it for at most eight hours;
    opening the normal launcher starts a fresh session, never a capture.
    """
    def __init__(self,release,permit_path):
        self.release=Path(release).resolve();self.permit_path=Path(permit_path)
        self.permit=read_document(self.permit_path);self.deadline=time.monotonic()+8*3600
        self.plan=prepare(release,'local-assistant')
        self.plan.update(state=self.permit['state'],capture=True,voice=True,
                         profile='spoken-accounts',scope='Explicit on-demand local or included-account conversation',
                         providers=list(SPOKEN_PROVIDERS),account_attempt_ceiling=100,gemini=True,
                         status='OWNER_AUTHORIZED_ON_DEMAND')
        self.acceptance={'authority':'current user request; not an Architecture attestation',
                         'request_sha256':REQUEST_HASH,'permit':str(self.permit_path)}
        self.check()
    def check(self,*,provider=None,operation=None):
        require(canon(read_document(self.permit_path))==canon(self.permit) and self.permit.get('enabled') is True,'Spoken conversation permission changed or disabled')
        require(self.permit.get('schema')=='jarvis.spoken-owner-permit/1' and self.permit['request_sha256']==REQUEST_HASH,'Wrong spoken-conversation authority')
        require(hashlib.sha256(Path(self.permit['request_path']).read_bytes()).hexdigest()==REQUEST_HASH,'Owner request changed')
        require(self.permit['manifest_sha256']==self.plan['manifest_sha256'],'Wrong spoken package')
        require(time.monotonic()<self.deadline,'This conversation window has expired; reopen JARVIS')
        if provider is not None:require(provider in SPOKEN_PROVIDERS,'This conversation supports Qwen, GPT account and Gemini account only')
        require(operation is None,'Other native integrations remain held')
        return True

def default_device(flow):
    """Resolve Windows multimedia default to an exact ID; no stream is opened."""
    import winreg
    ole=c.WinDLL('ole32')
    ole.CoInitializeEx.argtypes=[c.c_void_p,c.c_uint32];ole.CoInitializeEx.restype=c.c_int32
    ole.CoCreateInstance.argtypes=[c.POINTER(GUID),c.c_void_p,c.c_uint32,c.POINTER(GUID),c.POINTER(c.c_void_p)];ole.CoCreateInstance.restype=c.c_int32
    ole.CoTaskMemFree.argtypes=[c.c_void_p];ole.CoUninitialize.argtypes=[]
    enum=c.c_void_p();device=c.c_void_p();value=c.c_void_p()
    _hr(ole.CoInitializeEx(None,0))
    try:
        _hr(ole.CoCreateInstance(c.byref(GUID('BCDE0395-E52F-467C-8E3D-C4579291692E')),None,1,c.byref(GUID('A95664D2-9614-4F35-A746-DE8DB63617E6')),c.byref(enum)))
        _hr(_method(enum,4,c.c_int32,c.c_int32,c.c_int32,c.POINTER(c.c_void_p))(enum,flow,1,c.byref(device)))
        _hr(_method(device,5,c.c_int32,c.POINTER(c.c_void_p))(device,c.byref(value)))
        identity=c.wstring_at(value);name=identity
        key='SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\MMDevices\\Audio\\'+('Capture' if flow else 'Render')+'\\'+identity.rsplit('.',1)[-1]+'\\Properties'
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,key) as k:
            name=winreg.QueryValueEx(k,'{a45c254e-df1c-4efd-8020-67d146a850e0},2')[0]
        return {'id':identity,'name':str(name)}
    finally:
        if value.value:ole.CoTaskMemFree(value)
        for obj in (device,enum):
            if obj.value:_method(obj,2,c.c_uint32)(obj)
        ole.CoUninitialize()

def audio_metadata():
    from .local_whisper import runtime
    config=runtime();mic=default_device(1);speaker=default_device(0)
    require(any(r['id']==mic['id'] for r in capture_metadata()),'Windows default microphone is unavailable')
    binding={'endpoint':mic['id'],'recognizer':config['identity'],'culture':'en'}
    output='wasapi-render:'+speaker['id'];inspect_endpoint(output)
    return {'input':binding,'output':output,'microphone':mic['name'],
            'speaker':speaker['name'],'recognizer':'Whisper small.en (local CPU)','audio_stream_opened':False}

class SpokenVoice(OnDemandVoice):
    capture_marker=None
    def _recognize(self,t,folder,from_file=False):
        from .local_whisper import recognize
        require(not from_file,'Talk requires the exact selected microphone')
        self.capture_marker=Path(folder)/'listening.ready'
        self.capture_complete=Path(folder)/'capture.complete'
        p=self._admit(t)
        return recognize(self,t,folder,p['input_binding'])

class VoiceTurn:
    """Immutable admission plus owner-thread result checks; no Tk in workers."""
    def __init__(self,activation,journal):
        self.activation=activation;self.journal=Path(journal);self.current=None
    def record(self,event,**fields):
        self.journal.parent.mkdir(parents=True,exist_ok=True)
        with self.journal.open('a',encoding='utf-8') as stream:
            stream.write(canon(dict(at=now(),event=event,**fields))+'\n');stream.flush();os.fsync(stream.fileno())
    def admit(self,plan):
        self.activation.check(provider=plan['scope']['slot'])
        require(self.current is not None and canon(plan)==self.current['wire'] and not self.current['cancelled'],'Voice admission changed or cancelled')
        return True
    def begin(self,plan,voice):
        require(self.current is None,'Another spoken operation is active')
        self.activation.check(provider=plan['scope']['slot'])
        self.current={'wire':canon(plan),'scope':plan['scope'],'cancelled':False}
        try:
            self.record('voice_admitted',plan=plan,owner_request_sha256=REQUEST_HASH)
            ticket=voice.begin_plan(plan);self.current['ticket']=ticket
            return ticket
        except Exception:self.current=None;raise
    def cancel(self):
        if self.current:self.current['cancelled']=True
    def finish(self,voice,result,error,current_scope):
        operation=self.current;require(operation is not None,'No voice result is pending')
        ticket=operation['ticket']
        try:
            require(ticket.finished,'Voice worker has not finished')
            valid=not operation['cancelled'] and not ticket.cancel.is_set() and operation['scope']==current_scope
            self.record('voice_returned',ticket=ticket.id,kind=ticket.kind,accepted=valid,
                        result=result,error=error)
            voice.finish(ticket)
            return ticket.kind,valid and not error and not (result or {}).get('stopped')
        finally:self.current=None

class SpokenConsole(CandidateConsole):
    brain_order=SPOKEN_PROVIDERS
    def __init__(self,root,store,activation,*,provider_factories=None):
        self.spoken_ready=None;self.audio_error=None;self.turn=None;self.voice_scope=None
        self.activation=activation;self.spoken_mode=True
        super().__init__(root,store,activation.release)
        self.router,_=compose(activation,provider_factories=provider_factories)
        self.router.set_account_limit(100)
        self.conversation=ConversationService(store,self.router)
        if self.slot() not in SPOKEN_PROVIDERS:self.choose_brain('public-qwen4')
        self.phase_set('READY')
        retained=store.db.execute("SELECT value FROM settings WHERE key='ui:retained_drafts'").fetchone()
        if retained:
            self._session_drafts.update(json.loads(retained[0]));self._restore_draft()
        root.title('J.A.R.V.I.S. '+VERSION+' | Conversation')
        self.turn=VoiceTurn(activation,Path(activation.plan['state']).parent/'voice-events.jsonl')
        self.mic_btn.configure(text='Talk',style='Primary.TButton')
        self.talk_status=ttk.Label(self.prompt.master,textvariable=self.status,wraplength=750,style='Muted.TLabel')
        self.talk_status.pack(fill='x',before=self.prompt,pady=(4,2))
        self.send_btn.configure(command=self.send)
        self.refresh_status()
        self.speak_btn.configure(text='Speak reply')
        self.auto.set(True)
        saved=store.db.execute("SELECT value FROM settings WHERE key='ui:spoken_preferences'").fetchone()
        preferences=json.loads(saved[0]) if saved else {}
        if isinstance(preferences,dict):
            if preferences.get('session') in {row['id'] for row in self.public_sessions()}:
                self.refresh_sessions(preferences['session'])
            if type(preferences.get('speak_replies')) is bool:self.auto.set(preferences['speak_replies'])
        self.account_limit_btn.pack_forget()
        self.local_notice.set('Choose Qwen, GPT account or Gemini. Talk sends once to the selected model and reads its reply. Use non-sensitive conversation. No paid APIs or tools.')
        self.status.set('Checking microphone and speaker names. Nothing is listening.')
        self.show_page('Command')
        self.root.after(100,self.check_audio)
    def refresh_sessions(self,session):
        speak=self.auto.get() if hasattr(self,'auto') else None
        super().refresh_sessions(session)
        if speak is not None:self.auto.set(speak)
    def select_session(self,event=None):
        if self.busy:return
        speak=self.auto.get()
        super().select_session(event)
        self.auto.set(speak)
    def check_audio(self):
        if self.busy:return
        self.phase_set('CHECKING AUDIO');self.set_busy(True)
        def check():
            result=audio_metadata()
            path=Path(self.activation.plan['state']).parent/'audio-selection.json'
            path.write_text(canon(result)+'\n',encoding='utf-8')
            return result
        self.worker('review_voice',check)
    def _spoken_scope(self):
        return {'project':getattr(self,'selected_project',None),'session':self.session,
                'slot':self.slot(),'draft':self.prompt.get('1.0','end-1c'),
                'policy_binding':fingerprint(self.activation.permit)}
    def listen(self):
        if self.busy:return
        if not self.spoken_ready:
            self.status.set(self.audio_error or 'Audio is not ready. Reopen JARVIS after connecting your microphone.');return
        if self.prompt.get('1.0','end-1c').strip():
            self.status.set('Your typed draft is still here. Send it or clear it before Talk.');return
        try:
            self.activation.check(provider=self.slot())
            self.voice_scope=self._spoken_scope()
            p=proposal('listen',self.voice_scope,input_binding=self.spoken_ready['input'])
            ticket=self.turn.begin(p,self.voiceio)
        except Exception as e:self.status.set(str(e));return
        self.show_page('Command');self.phase_set('PREPARING MICROPHONE');self.set_busy(True)
        self.stop_voice_btn.configure(state='normal')
        self.status.set('Getting microphone ready… wait for “Listening — speak now”.')
        self.voiceio.capture_marker=None
        self.voiceio.capture_complete=None
        self.worker('review_voice',lambda:self.voiceio.run(ticket))
        self.root.after(80,lambda:self.watch_microphone(ticket))
    def watch_microphone(self,ticket):
        if not self.turn.current or self.turn.current['ticket'] is not ticket or ticket.finished:return
        marker=self.voiceio.capture_marker
        complete=getattr(self.voiceio,'capture_complete',None)
        if complete and complete.exists():
            self.phase_set('TRANSCRIBING')
            self.status.set('Microphone stopped. Whisper is transcribing locally…');return
        if marker and marker.exists() and self.phase!='LISTENING':
            self.phase_set('LISTENING')
            self.status.set('Listening — speak now. Up to 8 seconds; '+MODEL_NAMES[self.slot()]+' will answer automatically.')
        self.root.after(80,lambda:self.watch_microphone(ticket))
    def receive_voice_result(self,result,error):
        if self.phase=='CHECKING AUDIO':
            self.set_busy(False);self.phase_set('READY')
            if error or not result or 'input' not in result:
                self.audio_error=error or (result or {}).get('reason','Audio unavailable')
                self.status.set(self.audio_error);return
            self.spoken_ready=result
            self.voiceio=SpokenVoice(lane=self.store.lane,admission=self.turn.admit,
                                    output_endpoint=result['output'],input_binding=result['input'])
            self.mic_btn.configure(state='normal')
            self.status.set('Ready. Press Talk. Microphone: '+result['microphone']+' · Speaker: '+result['speaker'])
            self.local_notice.set('Talk uses '+result['microphone']+' and '+result['recognizer']+'. Replies play on '+result['speaker']+'. Listening starts only on Talk.')
            return
        if self.turn.current is None:return super().receive_voice_result(result,error)
        try:
            kind,valid=self.turn.finish(self.voiceio,result,error,self._spoken_scope())
        except Exception as e:
            self.phase_set('HELD');self.status.set('Voice receipt needs attention: '+str(e));return
        self.set_busy(False);self.phase_set('READY')
        if not valid:
            self.status.set(error or 'Voice stopped or selection changed. Nothing further was sent.');return
        if kind=='listen':
            if not result or not result.get('text','').strip():
                self.status.set('No words recognized. Press Talk to try another utterance.');return
            self.prompt.insert('1.0',result['text']);self.update_context()
            self.send()
        else:self.status.set('Reply played. Press Talk for a follow-up in this conversation.' if result and result.get('played') else (result or {}).get('reason','Speech was not played; the reply remains visible.'))
    def send(self):
        if self.busy:return
        try:
            slot=self.slot();self.activation.check(provider=slot)
            q=self.prompt.get('1.0','end-1c').strip()
            review=self.conversation.prepare(self.session,slot,q)
            # The current owner request grants one selected-route turn per Talk/Send.
            # Exact payload binding, durable reservation and receipt are retained.
            dispatch=self.conversation.start(review,approved=True)
        except Exception as e:self.status.set(str(e));return
        self.show_page('Command')
        self.active=(dispatch.request,dispatch.binding);self.prompt.delete('1.0','end')
        self.render();self.phase_set('REQUEST ACTIVE');self.set_busy(True,True)
        self.status.set(MODEL_NAMES[slot]+' is answering… '+(str(review.omitted)+' older exchanges omitted. ' if review.omitted else '')+'No external actions.')
        self.worker('chat',lambda:self.conversation.execute(dispatch))
    def speech(self):
        if self.busy:return
        rows=[r for r in self.store.history(self.session) if r['state']=='complete' and r['answer']]
        if not rows:return
        if not self.spoken_ready:
            self.status.set('Answer is visible. Audio is unavailable: '+str(self.audio_error));return
        row=rows[-1]
        try:
            scope=self._spoken_scope()
            p=proposal('speak',scope,row['answer'],fingerprint({'request':row['id'],'answer':row['answer']}))
            ticket=self.turn.begin(p,self.voiceio)
        except Exception as e:self.status.set('Answer is visible; speech unavailable: '+str(e));return
        self.phase_set('SPEAKING');self.set_busy(True)
        self.status.set('Reading the reply aloud. Stop voice is available.')
        self.worker('review_voice',lambda:self.voiceio.run(ticket,row['answer']))
    def stop_voice(self):
        if self.turn and self.turn.current:
            self.turn.cancel();Experience.stop_voice(self)
        else:super().stop_voice()
    def choose_brain(self,slot):
        if self.busy:return
        if slot=='public-codex':slot='public-codex-sol'
        if slot not in SPOKEN_PROVIDERS:
            if hasattr(self,'status'):self.status.set('That route remains held. Choose Qwen, GPT account or Gemini account.')
            return
        super().choose_brain(slot)
        if hasattr(self,'send_btn'):self.send_btn.configure(text='Send to '+MODEL_NAMES[slot],command=self.send)
    def refresh_status(self):
        IntegratedConsole.refresh_status(self)
        for slot,value in self.brain_states.items():
            value.set('ON-DEMAND LOCAL' if slot=='public-qwen4' else 'ACCOUNT · NO PAID API')
        slot=self.slot()
        if slot in SPOKEN_PROVIDERS:
            target='Runs locally on this PC.' if slot=='public-qwen4' else 'Uses your '+('GPT' if slot=='public-codex-sol' else 'Google')+' account. Sends this message and recent conversation context.'
            self.readiness.set(MODEL_NAMES[slot]+' · selected for Talk and Send\n'+target+'\nNo paid API, automatic retry or fallback.')
            if hasattr(self,'send_btn'):self.send_btn.configure(text='Send to '+MODEL_NAMES[slot],command=self.send)
    def check(self):
        if self.slot() in SPOKEN_PROVIDERS:Experience.check(self)
    def account_limit(self):
        self.status.set('Account conversation is enabled. Each Talk/Send makes one request; no paid API or fallback.')
    def key_dialog(self,slot):self.status.set('This conversation uses existing accounts. Paid API keys are not accepted.')
    def limit_dialog(self):self.status.set('Paid API usage is disabled.')
    def render(self):
        super().render()
        if not self.store.history(self.session):
            self.chat.configure(state='normal');self.chat.delete('1.0','end')
            self.chat.insert('end','JARVIS\n','brain')
            self.chat.insert('end','Press Talk, wait for “Listening — speak now”, then speak a short question. Your selected model answers here and aloud. Switch models at any time between turns; this conversation stays here.\n\nYou can also type and use Send.\n','body')
            self.chat.configure(state='disabled')
    def set_busy(self,flag,cancel=False):
        auto=self.auto.get() if hasattr(self,'auto') else False
        super().set_busy(flag,cancel)
        if hasattr(self,'auto'):
            self.auto.set(auto);self.auto_box.configure(state='disabled' if flag else 'normal')
        if not flag and hasattr(self,'mic_btn'):self.mic_btn.configure(state='normal' if self.spoken_ready else 'disabled')


    def close(self):
        if self.busy and self.turn and self.turn.current:
            self.stop_voice();return
        if not self.busy:
            self._remember_draft()
            with self.store.tx():
                self.store.db.execute("INSERT INTO settings VALUES('ui:retained_drafts',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(canon(self._session_drafts),))
            with self.store.tx():
                self.store.db.execute("INSERT INTO settings VALUES('ui:spoken_preferences',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(canon({'session':self.session,'speak_replies':bool(self.auto.get())}),))
        super().close()
