"""Ephemeral exact input selection. Metadata and fixtures never grant capture authority."""
import copy
from .state import require, fingerprint

INPUT_ADAPTER_HOLD = 'Exact microphone and recognizer binding required; default-microphone fallback is disabled.'

def synthetic_observation():
    return dict(origin='synthetic', microphone_error=None, recognizer_error=None,
        microphones=[dict(id='synthetic:microphone', name='Synthetic microphone — no audio device', state='active')],
        recognizers=[dict(id='synthetic:recognizer', name='Synthetic transcript fixture', culture='en-US')],
        audio_stream_opened=False)

class DictationReadiness:
    def __init__(self):
        self.observation=None; self.microphone=None; self.recognizer=None; self.revision=0

    def clear(self):
        self.revision+=1; self.observation=None; self.microphone=None; self.recognizer=None

    def observe(self, observation):
        # Failure never leaves previously ready identities selected.
        self.clear()
        require(isinstance(observation,dict) and observation.get('origin') in ('synthetic','windows-metadata'), 'Unknown dictation observation origin')
        require(observation.get('audio_stream_opened') is False,'Readiness must not open audio')
        for key,error in (('microphones','microphone_error'),('recognizers','recognizer_error')):
            rows=observation.get(key)
            require(isinstance(rows,list) and len(rows)<=64,'Unbounded dictation inventory')
            require(observation.get(error) is None or isinstance(observation[error],str),'Invalid observation error')
            require(not observation.get(error) or not rows,'Failed observation cannot supply ready identities')
            ids=[]
            for row in rows:
                require(isinstance(row,dict) and isinstance(row.get('id'),str) and 0<len(row['id'])<=1024,'Missing exact dictation identity')
                require(isinstance(row.get('name'),str) and 0<len(row['name'])<=1024,'Missing dictation name')
                if key=='microphones': require(row.get('state')=='active','Inactive microphone in ready inventory')
                else: require(isinstance(row.get('culture'),str) and 0<len(row['culture'])<=128,'Missing recognizer culture')
                ids.append(row['id'])
            require(len(ids)==len(set(ids)),'Ambiguous duplicate dictation identities')
        self.observation=copy.deepcopy(observation)

    def select(self, microphone, recognizer):
        self.revision+=1; self.microphone=None; self.recognizer=None
        require(self.observation is not None,'Check readiness or load the synthetic fixture first')
        for key,value in (('microphones',microphone),('recognizers',recognizer)):
            require(value is None or sum(r['id']==value for r in self.observation[key])==1,'Selected dictation identity is unavailable')
        self.microphone=microphone; self.recognizer=recognizer

    def report(self):
        o=self.observation
        if o is None:
            return dict(origin='unchecked',microphone=None,recognizer=None,synthetic_ready=False,
                        capture_ready=False,reasons=['Microphone and recognizer metadata have not been checked.'])
        reasons=[]
        for key,selected,label,error in (('microphones',self.microphone,'microphone','microphone_error'),
                                        ('recognizers',self.recognizer,'recognizer','recognizer_error')):
            if o[error]: reasons.append(label.capitalize()+' metadata unavailable: '+o[error])
            elif not o[key]: reasons.append('No active capture endpoint visible to this process.' if key=='microphones' else 'No Windows System.Speech recognizer visible to this process. Check the normal Windows desktop context; a restricted process can hide installed recognizers.')
            elif selected is None: reasons.append('Select an exact '+label+'.')
        fixture=o['origin']=='synthetic'
        if not fixture:
            reasons.append('Microphone capture and native recognition remain held; default-microphone fallback is disabled.')
        return dict(origin=o['origin'],microphone=self.microphone,recognizer=self.recognizer,
                    synthetic_ready=fixture and not reasons,capture_ready=False,reasons=reasons)

    def binding(self):
        require(self.report()['synthetic_ready'],'Synthetic dictation is not ready: '+' '.join(self.report()['reasons']))
        return fingerprint(dict(revision=self.revision,observation=self.observation,
                                microphone=self.microphone,recognizer=self.recognizer))

    def verify(self, binding):
        require(binding==self.binding(),'Microphone or recognizer readiness changed; review again')
