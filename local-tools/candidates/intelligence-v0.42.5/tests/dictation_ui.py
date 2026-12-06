"""Normal held candidate + real Tk/Store/worker, injected text and metadata only."""
import json,sys,time,threading,tkinter as tk
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_derived_notes import DerivedTests
from jarvis.candidate import CandidateConsole
from jarvis.dictation_readiness import synthetic_observation
from jarvis.snapshots import logical_fingerprint

checks={};errors=[];gate=threading.Event();app=None
def check(name,value):
    checks[name]=bool(value)
    if not value:raise AssertionError(name)
def pump(condition=None):
    condition=condition or (lambda:not app.busy and app.project_job is None)
    end=time.monotonic()+10
    while not condition() and time.monotonic()<end:root.update();time.sleep(.005)
    root.update();assert condition(),app.status.get()
def fixture():
    app.use_synthetic_dictation();app.dictation_microphone.current(0);app.dictation_recognizer.current(0);app.select_dictation_readiness()
def draft(text):app.prompt.configure(state='normal');app.prompt.delete('1.0','end');app.prompt.insert('1.0',text)
def edit(text):app.voice_editor.delete('1.0','end');app.voice_editor.insert('1.0',text)
def receive():app.preview_voice_listen();app.receive_synthetic_transcript();pump()

f=DerivedTests()
with patch('subprocess.Popen',side_effect=AssertionError('No native process')) as process,patch('socket.socket',side_effect=AssertionError('No network')) as network:
    f.setUp()
    try:
        prepared,_=f.execute(answer='Synthetic existing answer')
        root=tk.Tk();root.withdraw();root.report_callback_exception=lambda t,v,b:errors.append(str(v))
        with patch('jarvis.dictation_console.observe',side_effect=AssertionError('No automatic probe')) as observer:
            app=CandidateConsole(root,f.s,ROOT);root.update();observer.assert_not_called()
        app.selected_project=f.project;app.refresh_projects();app.refresh_sessions(prepared['session']);root.update();draft('Existing draft')
        initial=logical_fingerprint(f.s.db)
        check('initial_unchecked_no_default',app.dictation_readiness.report()['origin']=='unchecked')
        check('native_speech_owner_preserved',app.voiceio.synthetic is None and app.dictation_engine.synthetic is not None and app.dictation_engine.lane is f.s.lane)
        check('unchecked_receive_refused',app.project_action(app.receive_synthetic_transcript) is False)
        app.use_synthetic_dictation()
        check('fixture_not_auto_selected',app.dictation_microphone.current()==-1 and app.dictation_recognizer.current()==-1)
        app.dictation_microphone.current(0);app.select_dictation_readiness()
        check('missing_recognizer_refused',app.project_action(app.preview_voice_listen) is False)
        app.dictation_recognizer.current(0);app.select_dictation_readiness()
        check('no_preview_refused',app.project_action(app.receive_synthetic_transcript) is False)
        receive();check('transcript_only_in_editor',app.prompt.get('1.0','end-1c')=='Existing draft' and app.voice_pending['synthetic'])
        edit('Reviewed synthetic line');app.preview_voice_draft();edit('Changed after preview')
        check('edited_after_preview_refused',app.project_action(app.accept_voice_draft) is False)
        app.preview_voice_draft();app.accept_voice_draft()
        check('accept_appends_unsent_only',app.prompt.get('1.0','end-1c')=='Existing draft\nChanged after preview' and app.voice_pending is None)
        check('no_store_or_request_mutation',logical_fingerprint(f.s.db)==initial)
        check('duplicate_accept_refused',app.project_action(app.accept_voice_draft) is False)
        receive();app.preview_voice_draft();app.select_dictation_readiness()
        check('selection_change_discards_review',app.voice_pending is None and app.voice_draft_review is None and app.project_action(app.accept_voice_draft) is False)
        receive();app.preview_voice_draft();draft('New original draft')
        check('original_draft_change_refused',app.project_action(app.accept_voice_draft) is False)
        app.stop_voice();check('stop_preserves_original',app.prompt.get('1.0','end-1c')=='New original draft')
        # Metadata success with zero recognizers is not reported as a permission failure.
        metadata=synthetic_observation();metadata.update(origin='windows-metadata',recognizers=[])
        with patch('jarvis.dictation_console.observe',return_value=metadata):app.refresh_dictation_readiness();pump()
        check('metadata_no_recognizer_explicit','No installed Windows System.Speech recognizer' in app.dictation_status.get())
        check('native_metadata_not_capture_ready',not app.dictation_readiness.report()['capture_ready'] and app.project_action(app.receive_synthetic_transcript) is False)
        metadata['recognizer_error']='Permission error'
        with patch('jarvis.dictation_console.observe',return_value=metadata):app.refresh_dictation_readiness();pump()
        check('failed_query_not_claimed_absent','metadata unavailable' in app.dictation_status.get() and 'No installed' not in app.dictation_status.get())
        # Selection changes during an active synthetic worker discard its late result.
        fixture();adapter=app.dictation_engine.synthetic;original=adapter.run;entered=threading.Event()
        def delayed(t,text=None):entered.set();assert gate.wait(8);return original(t,text)
        with patch.object(adapter,'run',side_effect=delayed):
            app.preview_voice_listen();app.receive_synthetic_transcript();pump(entered.is_set)
            ticket=app.voice_operation['ticket'];app.select_dictation_readiness()
            check('changed_selection_cancels_owned_worker',ticket.cancel.is_set() and f.s.lane.current.owner==ticket.id)
            gate.set();pump();check('late_result_discarded_lane_released',app.voice_pending is None and f.s.lane.current is None)
        # Closing waits for cancellation of the dedicated fixture engine, not speech's engine.
        fixture();gate.clear();entered.clear()
        with patch.object(adapter,'run',side_effect=delayed):
            app.preview_voice_listen();app.receive_synthetic_transcript();pump(entered.is_set);app.close()
            check('close_cancels_dedicated_engine',app.voice_operation['ticket'].cancel.is_set() and not app.closing)
            gate.set();pump()
        check('no_unexpected_store_changes',logical_fingerprint(f.s.db)==initial)
        check('no_native_process_or_network',not process.called and not network.called)
        check('no_callback_errors',not errors)
        app.close();check('closed_without_pending',app.voice_pending is None)
    finally:
        gate.set()
        if app and not app.closing:app.close()
        f.tearDown()
report=dict(passed=all(checks.values()),checks=checks,scope='Actual hidden Tk/Store/worker in normal held candidate; synthetic text and injected metadata only; process/network tripwires; no physical audio claim')
target=ROOT/'engineering-evidence/dictation-001';target.mkdir(exist_ok=True)
(target/'ui.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps(report,indent=2))
