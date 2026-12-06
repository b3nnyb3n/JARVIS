"""Actual Tk widgets and SQLite, virtual display on Linux. No real AI or Windows voice."""
import pathlib,tempfile,time,tkinter as tk,json
from jarvis.app import App
from jarvis.state import Store,SLOTS
from jarvis.provider import LocalProvider

def wait(root,app):
    end=time.monotonic()+5
    while app.busy and time.monotonic()<end:root.update();time.sleep(.02)
    assert not app.busy,app.status.get()
checks={}
with tempfile.TemporaryDirectory() as d:
    p=pathlib.Path(d);store=Store(p/'test.sqlite');root=tk.Tk();root.withdraw();voices=[]
    app=App(root,store,LocalProvider(p/'missing.json'),voice=lambda x:voices.append(x) or {'played':True},confirm=lambda *x:True)
    root.update();s=app.session
    app.prompt.insert('1.0','Synthetic marker 42');app.send_btn.invoke();wait(root,app)
    checks['actual_send_and_demo_reply']='[DEMONSTRATION' in app.chat.get('1.0','end') and len(store.history(s))==1
    app.speak_btn.invoke();wait(root,app);checks['speech_button_dispatches_completed_reply']=len(voices)==1 and 'marker 42' in voices[0]
    app.auto_speak.set(True);app.prompt.insert('1.0','Second synthetic turn');app.send_btn.invoke();wait(root,app)
    # Wait for optional speech dispatch, which starts inside the chat completion poll.
    wait(root,app);checks['auto_speech_opt_in']=len(voices)==2
    checks['conversation_context_retained']='Retained prior complete exchanges: 1' in app.chat.get('1.0','end')
    app.new_local.invoke();root.update();local=app.session
    checks['local_and_demo_separate']=local!=s and store.context(local)[0]==[]
    app.prompt.insert('1.0','Synthetic local probe');app.send_btn.invoke();root.update();checks['locked_local_no_request']='No accepted' in app.status.get() and store.history(local)==[]
    app.brain.set(SLOTS['gpt']);app.on_brain();app.send_btn.invoke();root.update();checks['cloud_locked']='not enabled' in app.status.get() and store.history(local)==[]
    app.brain.set(SLOTS['ollama-llama7']);app.on_brain();app.check.invoke();wait(root,app);checks['activation_button_no_inference']='No accepted' in app.status.get()
    app.refresh_sessions(s);checks['session_switch_restores_history']='Second synthetic turn' in app.chat.get('1.0','end')
    app.close();store.close();store=Store(p/'test.sqlite');root=tk.Tk();root.withdraw();app=App(root,store,LocalProvider(p/'missing.json'),confirm=lambda *x:True);app.refresh_sessions(s);root.update();checks['restart_restores_both_sessions']=len(store.sessions())==2 and 'marker 42' in app.chat.get('1.0','end');app.close();store.close()
print(json.dumps(checks,indent=2));assert all(checks.values()),checks
