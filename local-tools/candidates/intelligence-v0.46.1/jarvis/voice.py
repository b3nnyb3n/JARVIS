"""Legacy speech entry point, delegated to the owned cancellable native adapter."""
from .voice_io import VoiceIO

def speak(text, playback=True):
    voice = VoiceIO()
    return voice.run(voice.begin('speak'), text, playback=playback)
