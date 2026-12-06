"""Owner-authorized on-demand conversation, using the retained Store and adapters.

No microphone or provider is entered on launch. Talk is one bounded capture and
one request to the explicitly selected model. All replies use ConversationService.
"""
import ctypes as c
import webbrowser
import hashlib,json,os,threading,time
from pathlib import Path
from tkinter import ttk, StringVar
from .composition import Activation,prepare,read_document,package_identity,compose
from .candidate import CandidateConsole,IntegratedConsole
from .conversation import ConversationService
from .experience import Experience
from .multi import ACCOUNT
from . import VERSION

# Presentation preserves every existing route; only admitted routes may execute.
SPOKEN_PROVIDERS=('public-qwen4','public-qwen9','public-codex-sol','public-codex','public-gemini')
DISPLAY_PROVIDERS=('public-qwen4','public-qwen9','public-codex-sol','public-codex','gemini-web','public-gemini','public-llama7','public-gemini-api','public-qwen27','public-venice','public-gpt')
MODEL_NAMES={'public-qwen4':'Qwen 4B','public-qwen9':'Qwen 9B','public-codex-sol':'GPT-6.2 Sol','public-codex':'GPT-6 Astra','public-gemini':'Gemini - Antigravity'}
HELD_ROUTES={
    'gemini-web':('PERSONAL ACCOUNT / WEBSITE','Gemini account','Open Gemini and sign in with your normal account. Chat takes place on the Gemini website. JARVIS keeps this conversation here; it does not automatically send your draft or read browser replies.'),
    'public-gemini-api':('CONNECTION PENDING','Gemini - direct SDK connection','The separate Gemini SDK integration is retained. Provider-side connection and no-charge entitlement are not verified. Sending stays off; your draft and conversation stay here.'),
    'public-llama7':('INSTALLED / CHAT NOT ENABLED','Llama 7B','The installed model and adapter are retained. Its runtime test passed; its answer failed the arithmetic check. Talk and Send are not enabled for this route.'),
    'public-qwen27':('PARKED / LOAD HELD','Qwen 27B','The model and integration are retained. Loading and inference remain parked.'),
    'public-venice':('PAID API DISABLED','DeepSeek - Venice API','The existing Venice API integration is retained. Paid APIs are disabled; no request will be sent.'),
    'public-gpt':('PAID API DISABLED','GPT - OpenAI API','This is the separate metered API route. Use GPT-6.2 Sol or GPT-6 Astra through your GPT account for included usage.')}

from .on_demand_voice import OnDemandVoice,proposal
from .state import require,GateError,canon,fingerprint,now
from .dictation_observer import capture_metadata
from .endpoint_observer import GUID,_hr,_method,inspect_endpoint

REQUEST_HASH='a638888f95f9f7f937c1718539ee481d4c953524e8ad33562fc32b325f1b622f'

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
        if provider is not None:require(provider in SPOKEN_PROVIDERS,'This connection is retained but is not enabled for Talk or Send; see its readiness status')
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

    def before_run(self, ticket, text, playback):
        if ticket.kind == 'speak':
            # The daily speaker follows the Windows multimedia default. Resolve it
            # once for this utterance, before synthesis, on the voice worker.
            output = 'wasapi-render:' + default_device(0)['id']
            inspect_endpoint(output)
            self.output_endpoint = output
        super().before_run(ticket, text, playback)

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
        self.activation.check(provider=plan['scope']['slot'] if plan['kind']=='listen' else None)
        require(self.current is not None and canon(plan)==self.current['wire'] and not self.current['cancelled'],'Voice admission changed or cancelled')
        return True
    def begin(self,plan,voice):
        require(self.current is None,'Another spoken operation is active')
        self.activation.check(provider=plan['scope']['slot'] if plan['kind']=='listen' else None)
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
    brain_order=DISPLAY_PROVIDERS
    def __init__(self,root,store,activation,*,provider_factories=None):
        self.spoken_ready=None;self.audio_error=None;self.turn=None;self.voice_scope=None
        self.activation=activation;self.spoken_mode=True;self.preview_slot=None
        super().__init__(root,store,activation.release)
        self.router,_=compose(activation,provider_factories=provider_factories)
        self.router.set_account_limit(100)
        self.conversation=ConversationService(store,self.router)
        from .workspace_assistant import WorkspaceAssistant
        self.workspace_assistant=WorkspaceAssistant(self)
        if self.slot() not in DISPLAY_PROVIDERS:self.choose_brain('public-qwen4')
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
                if 'selected_project' in preferences:
                    saved_project = self.projects.bound(self.session) or preferences['selected_project']
                    if saved_project is None:
                        self.selected_project = None
                        self.project_choice.set('')
                    elif any(row['id'] == saved_project for row in self.projects.list()):
                        self.selected_project = saved_project
                        self.refresh_projects()
            if type(preferences.get('speak_replies')) is bool:self.auto.set(preferences['speak_replies'])
        self.account_limit_btn.pack_forget()
        self.local_notice.set('Workspace connected. Ask me to create a project, add a task, save a note, search registered sources or open a workspace view. Project context rules apply. No paid APIs.')
        self.status.set('Checking microphone and speaker names. Nothing is listening.')
        from .natural_voice import STYLES
        selected_style=preferences.get('voice_style','natural') if isinstance(preferences,dict) else 'natural'
        self.voice_style=StringVar(value=STYLES.get(selected_style,STYLES['natural']))
        self.voice_style_row=ttk.Frame(self.prompt.master)
        self.voice_style_row.pack(fill='x',before=self.talk_status,pady=(3,3))
        ttk.Label(self.voice_style_row,text='Voice: George · British male   ').pack(side='left')
        self.voice_style_box=ttk.Combobox(self.voice_style_row,textvariable=self.voice_style,values=list(STYLES.values()),state='readonly',width=19)
        self.voice_style_box.pack(side='left');self.voice_style_box.bind('<<ComboboxSelected>>',self.change_voice_style)
        self.preview_slot=self.slot()
        self.activation_controls=ttk.Frame(self.check_btn.master)
        self.activation_controls.pack(fill='x',before=self.check_btn,pady=(3,6))
        self.activate_btn=ttk.Button(self.activation_controls,text='Activate model',style='Primary.TButton',command=self.activate_model)
        self.activate_btn.pack(fill='x')
        self.provider_link=ttk.Button(self.activation_controls,text='Connection setup',command=self.open_selected_provider)
        self.provider_link.pack(fill='x',pady=(4,0))
        self.active_frame_label=ttk.Label(self.prompt.master,wraplength=750,style='Section.TLabel')
        self.active_frame_label.pack(fill='x',before=self.talk_status,pady=(3,2))
        ttk.Label(self.prompt.master,text='Workspace connected · instructions for every tab · ask “Explain Project tasks” or describe the work you want done.',wraplength=750,style='Muted.TLabel').pack(fill='x',before=self.prompt,pady=(2,4))
        self.workspace_guide_btn=ttk.Button(self.prompt.master,text='Workspace guide',command=self.show_workspace_guide)
        self.workspace_guide_btn.pack(anchor='w',before=self.prompt,pady=(0,4))
        for slot,(button,_) in self.brain_buttons.items():button.configure(command=lambda slot=slot:self.preview_model(slot))
        self.refresh_status()
        self.show_page('Command')
        self.render()
        self.workspace_assistant.controls.write_inventory(store.path.parent/'workspace-control-inventory.json')
        self.root.after(100,self.check_audio)
    def show_workspace_guide(self):
        from tkinter import Toplevel
        from tkinter.scrolledtext import ScrolledText
        from .workspace_guide import text
        existing=getattr(self,'_workspace_guide_window',None)
        if existing is not None and existing.winfo_exists():existing.lift();return
        window=Toplevel(self.root);self._workspace_guide_window=window
        window.title('JARVIS Workspace guide');window.geometry('880x690');window.minsize(500,350)
        page=ScrolledText(window,wrap='word',font=('Segoe UI',11),padx=15,pady=15)
        page.pack(fill='both',expand=True);page.insert('1.0',text());page.configure(state='disabled')
        ttk.Button(window,text='Close guide',command=window.destroy).pack(pady=8)
    def style_key(self):
        from .natural_voice import STYLES
        value=self.voice_style.get() if hasattr(self,'voice_style') else STYLES['natural']
        return next((key for key,label in STYLES.items() if label==value),'natural')
    def show_page(self,name):
        if hasattr(self,'workspace_assistant') and getattr(self,'page',None) not in (None,'Command'):
            self.workspace_assistant.controls.view=self.workspace_assistant.controls.active_view()
        return super().show_page(name)
    def change_voice_style(self,event=None):
        if self.busy:return
        if self.spoken_ready:self.voiceio.voice_style=self.style_key()
        self.save_spoken_preferences()
        self.status.set(self.voice_style.get()+' selected. It will be used for the next spoken reply.')
    def save_spoken_preferences(self):
        preferences = dict(session=self.session, speak_replies=bool(self.auto.get()),
                           voice_style=self.style_key(), selected_project=self.selected_project)
        with self.store.tx():
            self.store.db.execute("INSERT INTO settings VALUES('ui:spoken_preferences',?) "
                                  "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (canon(preferences),))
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
        if self.slot() not in SPOKEN_PROVIDERS:
            self.status.set(HELD_ROUTES[self.slot()][2]);return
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
            self.voiceio.voice_style=self.style_key()
            self.update_route_controls()
            self.status.set('Ready. Press Talk. Microphone: '+result['microphone']+' · Speaker: '+result['speaker'] if self.slot() in SPOKEN_PROVIDERS else HELD_ROUTES[self.slot()][2])
            self.local_notice.set('Talk uses '+result['microphone']+' and '+result['recognizer']+'. Replies use the current Windows output. Listening starts only on Talk.')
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
            self.send(input_mode='Talk')
        else:self.status.set('Reply played. Press Talk for a follow-up in this conversation.' if result and result.get('played') else (result or {}).get('reason','Speech was not played; the reply remains visible.'))
    def send(self, *, input_mode='typed', question=None):
        from .workspace_intent import stop_requested
        from .network_conversation import evidence
        q=self.prompt.get('1.0','end-1c').strip() if question is None else question
        stopping=stop_requested(q)
        if stopping and self.busy:
            self.workspace_assistant.stop_workflow()
            self.status.set('Workspace follow-up stopped for this conversation.')
            return
        if self.busy:return
        if not stopping and hasattr(self, 'conversation_image') and self.conversation_image.blocks_text():return
        try:
            require(q,'Type a message or press Talk first.')
            from .workspace_assistant import direct
            from .skills_integration import preflight
            skill_uses = [] if stopping else preflight(self.store, self.session, self.slot(), q)
            actions=direct(q,self.workspace_assistant.controls.views()) if not skill_uses and not evidence(q) else None
            if not actions and not skill_uses and not evidence(q):
                actions=self.workspace_assistant.reference_followup(q,self.slot())
            if actions:
                self.activation.check()
                self.prompt.delete('1.0','end')
                try:receipt=self.workspace_assistant.execute(q,actions)
                except Exception:
                    if not self.prompt.get('1.0','end-1c'):self.prompt.insert('1.0',q)
                    raise
                self.render();self.refresh_status()
                from_reference=receipt['state']=='complete' and all(a['op']=='catalogue_lookup' for a in actions)
                self.status.set('From the built-in JARVIS reference.' if from_reference else
                                'Workspace action '+receipt['state']+'. Result recorded in this conversation.')
                if self.auto.get() and not stopping:self.speech()
                return
            slot=self.slot();self.activation.check(provider=slot)
            from .skills_conversation import prepare_turn
            review,scope,skill_advisory=prepare_turn(self,q,slot,skill_uses,input_mode=input_mode)
            # The current owner request grants one selected-route turn per Talk/Send.
            # Exact payload binding, durable reservation and receipt are retained.
            dispatch=self.conversation.start(review,approved=True)
            self.workspace_assistant.capture(dispatch.request,scope)
        except Exception as e:self.status.set(str(e));return
        self.show_page('Command')
        self.active=(dispatch.request,dispatch.binding);self.prompt.delete('1.0','end')
        self.render();self.phase_set('REQUEST ACTIVE');self.set_busy(True,True)
        from .workspace_assistant import packet
        submitted = packet(review.question)
        if submitted and isinstance(submitted['w'].get('reference'),dict):
            detail = 'Using the built-in JARVIS operating reference.'
        elif evidence(review.question):
            detail = 'Using the selected Conversation evidence.'
        elif skill_advisory:
            detail = 'Skills guidance or selected history included; model workspace suggestions are advisory only.'
        else:
            detail = 'Workspace context included.' if scope is not None else 'Message uses the full context budget; workspace data omitted for this turn.'
        self.status.set(MODEL_NAMES[slot]+' is answering… '+(str(review.omitted)+' older exchanges omitted. ' if review.omitted else '')+detail)
        self.worker('chat',lambda:self.conversation.execute(dispatch))
    def prepare_workspace_result(self,rid,result):return self.workspace_assistant.response(rid,result)
    def finish_workspace_result(self,rid,state):return self.workspace_assistant.finish(rid,state)
    def latest_spoken_reply(self):
        from .workspace_assistant import visible_answer
        rows=[r for r in self.store.history(self.session) if r['state']=='complete' and r['answer']]
        receipts=self.workspace_assistant.recent(self.session,1)
        row=rows[-1] if rows else None
        local=receipts[0] if receipts else None
        if local and (not row or local['started']>=row['created']):
            text='\n'.join(r['text'] for r in local['results'])
            if row and local['plan'].get('origin_request')==row['id']:
                text=visible_answer(row)+'\nWorkspace '+local['state']+'. '+text
            if local.get('recovery'):text=local['recovery']+'\n'+text
            return text,fingerprint({'workspace_receipt':local['id'],'result':local['result_sha256']})
        if row:return visible_answer(row),fingerprint({'request':row['id'],'answer':row['answer']})
        return None,None
    def copy_last(self):
        text,_=self.latest_spoken_reply()
        if text:self.root.clipboard_clear();self.root.clipboard_append(text);self.status.set('Latest reply copied.')
    def speech(self):
        if self.busy:return
        text,source=self.latest_spoken_reply()
        if not text:return
        if not self.spoken_ready:
            self.status.set('Answer is visible. Audio is unavailable: '+str(self.audio_error));return
        try:
            from .natural_voice import spoken_text
            text=spoken_text(text)
            scope=self._spoken_scope()
            p=proposal('speak',scope,text,source,voice_style=self.style_key())
            ticket=self.turn.begin(p,self.voiceio)
        except Exception as e:self.status.set('Answer is visible; speech unavailable: '+str(e));return
        self.phase_set('SPEAKING');self.set_busy(True)
        self.status.set('Reading the reply aloud. Stop voice is available.')
        self.worker('review_voice',lambda:self.voiceio.run(ticket,text))
    def stop_voice(self):
        if self.turn and self.turn.current:
            self.turn.cancel();Experience.stop_voice(self)
        else:super().stop_voice()
    def preview_model(self,slot):
        if self.busy or slot not in DISPLAY_PROVIDERS:return
        self.preview_slot=slot;self.refresh_status()
        self.status.set('Selected '+self.display_labels[slot]+'. Click Activate model to use this choice in the conversation.')
    def activate_model(self):
        if self.busy:return
        slot=self.preview_slot or self.slot()
        self.choose_brain(slot);self.show_page('Command');self.prompt.focus_set()
        label=MODEL_NAMES.get(slot,HELD_ROUTES.get(slot,('',self.display_labels[slot],''))[1])
        self.status.set(label+' is active in this window. '+('Use Open Gemini / sign in for your personal account.' if slot=='gemini-web' else 'Use Talk or Send.' if slot in SPOKEN_PROVIDERS else HELD_ROUTES[slot][2]))
    def open_selected_provider(self):
        if self.busy:return
        if (self.preview_slot or self.slot())=='gemini-web':self.open_gemini()
        else:self.show_page('Connections')
    def open_gemini(self):
        if self.busy:return
        # Fixed public URL only. No draft, history, identifiers or credentials in it.
        try:
            opened=webbrowser.open('https://gemini.google.com/app',new=2)
            self.status.set('Gemini opened in your browser. Sign in there. Your JARVIS draft and conversation stay here.' if opened else 'Open https://gemini.google.com/app in your browser and sign in.')
        except Exception:self.status.set('Open https://gemini.google.com/app in your browser and sign in.')
    def choose_brain(self,slot):
        if self.busy or slot not in DISPLAY_PROVIDERS:return
        self.preview_slot=slot
        super().choose_brain(slot)
        if slot in HELD_ROUTES and hasattr(self,'status'):self.status.set(HELD_ROUTES[slot][2])
    def update_route_controls(self):
        if not hasattr(self,'send_btn'):return
        enabled=not self.busy and self.slot() in SPOKEN_PROVIDERS
        is_web=self.slot()=='gemini-web'
        self.send_btn.configure(text='Send to '+MODEL_NAMES[self.slot()] if self.slot() in SPOKEN_PROVIDERS else 'Run workspace request',command=self.send,state='disabled' if self.busy else 'normal')
        if hasattr(self,'activate_btn'):
            state='disabled' if self.busy else 'normal'
            self.activate_btn.configure(state=state);self.provider_link.configure(state=state)
        if hasattr(self,'mic_btn'):self.mic_btn.configure(state='normal' if enabled and self.spoken_ready else 'disabled')
    def refresh_status(self):
        IntegratedConsole.refresh_status(self)
        for slot,value in self.brain_states.items():
            value.set(HELD_ROUTES[slot][0] if slot in HELD_ROUTES else 'ON-DEMAND LOCAL' if slot in ('public-qwen4','public-qwen9') else 'GPT ACCOUNT / INCLUDED USAGE' if slot in ('public-codex','public-codex-sol') else 'ANTIGRAVITY ACCOUNT / INCLUDED USAGE')
        slot=self.slot()
        if slot in SPOKEN_PROVIDERS:
            target='Runs locally on this PC.' if slot in ('public-qwen4','public-qwen9') else 'Uses your '+('GPT account' if slot in ('public-codex','public-codex-sol') else 'Google account through Antigravity')+'. Sends this message and recent conversation context.'
            self.readiness.set(MODEL_NAMES[slot]+' · selected for Talk and Send\n'+target+'\nNo paid API, automatic retry or fallback.')
        elif slot in HELD_ROUTES:
            state,label,detail=HELD_ROUTES[slot]
            self.readiness.set(label+'\n'+state+'\n'+detail)
        self.update_route_controls()
        if hasattr(self,'active_frame_label'):
            active_name=MODEL_NAMES.get(slot,HELD_ROUTES.get(slot,('',self.display_labels[slot],''))[1])
            self.active_frame_label.configure(text='ACTIVE MODEL: '+active_name+(' - browser chat' if slot=='gemini-web' else ''))
            selected=self.preview_slot or slot
            from .workspace import BRAIN_INFO
            self.selected_label.set(BRAIN_INFO[selected][0])
            if selected!=slot:
                detail=HELD_ROUTES[selected][2] if selected in HELD_ROUTES else 'Click Activate model. Your conversation and draft remain in place.'
                self.readiness.set('Selected for activation\n'+detail)
            self.provider_link.configure(text='Open Gemini / sign in' if selected=='gemini-web' else 'Connection setup')
            for key,(button,card) in self.brain_buttons.items():
                button.configure(bg='#194458' if key==selected else '#081c28')
                if key==slot:self.brain_states[key].set(self.brain_states[key].get()+' / ACTIVE')
    def update_context(self):
        if self.slot()=='gemini-web':
            if hasattr(self,'context_status'):self.context_status.set('Gemini website conversation is separate. No JARVIS history or draft is sent automatically.')
            return
        super().update_context()
    def check(self):
        if self.slot() in SPOKEN_PROVIDERS:Experience.check(self)
        elif not self.busy:self.status.set(HELD_ROUTES[self.slot()][2])
    def account_limit(self):
        self.status.set('Account conversation is enabled. Each Talk/Send makes one request; no paid API or fallback.')
    def key_dialog(self,slot):self.status.set('This conversation uses existing accounts. Paid API keys are not accepted.')
    def limit_dialog(self):self.status.set('Paid API usage is disabled.')
    def render(self):
        super().render()
        if not self.store.history(self.session):
            self.chat.configure(state='normal');self.chat.delete('1.0','end')
            self.chat.insert('end','JARVIS\n','brain')
            self.chat.insert('end','Select a model on the left, then click Activate model. For connected local/account models, use Talk or Send here. Gemini personal account opens its website for sign-in and chat. This JARVIS conversation stays here.\n\nYou can also type and use Send.\n','body')
            self.chat.configure(state='disabled')
        if hasattr(self,'workspace_assistant'):
            receipts=self.workspace_assistant.recent(self.session)
            if receipts:
                self.chat.configure(state='normal')
                rows=self.store.history(self.session)
                for receipt in reversed(receipts):
                    following=next((r for r in rows if r['created']>receipt['started']),None)
                    at='request_'+following['id'] if following else 'end'
                    if not receipt['plan'].get('origin_request'):
                        self.chat.insert(at,'YOU · '+receipt['plan']['question']+'\n','you')
                    from_reference=receipt['state']=='complete' and receipt['results'] and all(
                        r.get('op')=='catalogue_lookup' for r in receipt['results'])
                    title='JARVIS · OPERATING REFERENCE' if from_reference else 'JARVIS WORKSPACE · '+receipt['state'].upper()
                    self.chat.insert(at,title+' · '+receipt['started'][:19]+' UTC\n','brain')
                    if receipt.get('recovery'):self.chat.insert(at,receipt['recovery']+'\n','meta')
                    for position,result in enumerate(receipt['results']):
                        if result.get('capability') == 'projects.search_sources' and hasattr(self,'project_search'):
                            self.project_search.card(self.chat, at, receipt, position, result)
                        else:
                            self.chat.insert(at,result['text']+'\n','body')
                    self.chat.insert(at,'\n','body')
                self.chat.configure(state='disabled');self.chat.see('end')
    def set_busy(self,flag,cancel=False):
        auto=self.auto.get() if hasattr(self,'auto') else False
        super().set_busy(flag,cancel)
        if hasattr(self,'auto'):
            self.auto.set(auto);self.auto_box.configure(state='disabled' if flag else 'normal')
        self.update_route_controls()
        if hasattr(self,'voice_style_box'):self.voice_style_box.configure(state='disabled' if flag else 'readonly')


    def close(self):
        if self.busy and self.turn and self.turn.current:
            self.stop_voice();return
        if not self.busy:
            self._remember_draft()
            with self.store.tx():
                self.store.db.execute("INSERT INTO settings VALUES('ui:retained_drafts',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(canon(self._session_drafts),))
            self.save_spoken_preferences()
        super().close()
