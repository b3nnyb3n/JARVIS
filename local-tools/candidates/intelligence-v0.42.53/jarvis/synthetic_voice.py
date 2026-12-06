"""Fixed in-memory fixture. No microphone, speech engine, audio or file access."""
from .state import require

class SyntheticVoice:
    identity='jarvis.synthetic-voice/1'
    def __init__(self):self.calls=[]
    def run(self,t,text=None):
        if t.cancel.is_set():return dict(stopped=True,synthetic=True)
        self.calls.append(dict(ticket=t.id,kind=t.kind,text=text))
        if t.kind=='listen':return dict(synthetic=True,text='Synthetic dictation: review the next project action.',microphone_used=False,audio_file_saved=False)
        require(isinstance(text,str) and 0<len(text.encode())<=8192,'Synthetic speech text bound')
        return dict(synthetic=True,simulated=True,played=False,microphone_used=False)
