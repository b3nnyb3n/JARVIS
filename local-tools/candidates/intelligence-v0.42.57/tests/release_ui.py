from jarvis.project_policy import Policies
"""Actual hidden Tk widgets/worker callbacks; synthetic data, no external effects."""
import json
import sys
import time
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_workbench import Workbench,ROOT
from jarvis.candidate import CandidateConsole
from jarvis.state import Store,GateError
from jarvis.resume import inspect_dependencies
from jarvis.release import EXPORT,GRANT,ATTEMPT
from jarvis.compatibility import inspect_state

def main():
    fixture=Workbench();fixture.setUp();checks={};errors=[];root=None
    def check(name,value):
        checks[name]=bool(value)
        if not value:raise AssertionError(name)
    def pump(app):
        deadline=time.monotonic()+10
        while app.project_job is not None:
            root.update();time.sleep(.01)
            if time.monotonic()>deadline:raise AssertionError('worker timeout')
        root.update()
    try:
        root=tk.Tk();root.withdraw();root.report_callback_exception=lambda t,v,b:errors.append(str(v))
        app=CandidateConsole(root,fixture.store,ROOT);root.update()
        app.selected_project=fixture.orchard;app.refresh_projects();app.bind_project()
        first=app.session;app.prompt.insert('1.0','Original unsent synthetic draft');app.new();second=app.session
        check('new_conversation_starts_empty',app.prompt.get('1.0','end-1c')=='')
        app.prompt.insert('1.0','Second unsent draft');app.refresh_sessions(first)
        check('original_draft_survives_new_and_switch',app.prompt.get('1.0','end-1c')=='Original unsent synthetic draft')
        app.refresh_sessions(second);check('second_draft_retained',app.prompt.get('1.0','end-1c')=='Second unsent draft')
        # Exercise actual selection handler, not only refresh_sessions.
        i=next(i for i,r in enumerate(app.rows) if r['id']==first);app.list.selection_clear(0,'end');app.list.selection_set(i);app.select_session()
        check('selection_handler_preserves_draft',app.prompt.get('1.0','end-1c')=='Original unsent synthetic draft')
        book=next(w for w in app.pages['Knowledge'].winfo_children() if isinstance(w,ttk.Notebook))
        check('export_integrated_same_store', 'Export / grant' in [book.tab(t,'text') for t in book.tabs()] and app.releases.store is app.store is app.resume.store is app.exchanges.store)
        note=fixture.note();seen=inspect_dependencies([note]);payload=app.resume.preview(fixture.orchard,[note['id']],seen)
        app.last_resume_stage=app.resume.stage(fixture.orchard,app.session,[note['id']],seen,payload, policy_binding=Policies(app.resume.store).admit(fixture.orchard,'reviewed_notes'))
        beats=[]
        def slow(*args,**kwargs):time.sleep(.08);return inspect_dependencies(*args,**kwargs)
        with patch('jarvis.release.inspect_dependencies',side_effect=slow):
            app.export_prepare();check('projection_uses_existing_worker_lane',app.busy and app.store.lane.current.kind=='review')
            root.after(5,lambda:beats.append(app.busy));pump(app)
        check('interface_responds_during_source_read',beats==[True])
        e=app.releases.get(EXPORT,app.export_id)
        check('new_export_uses_projection2',e['projection']==2 and json.loads(e['payload'])['schema']=='jarvis.public-export/2')
        check('exact_projection_displayed_without_structured_paths',app.export_view.get('1.0','end-1c')==e['payload'] and str(fixture.folder) not in e['payload'])
        with patch('jarvis.release_console.messagebox.askyesno',return_value=True):app.export_review()
        app.export_grant_preview()
        check('grant_has_explicit_synthetic_identity_and_one_attempt',app.grant_preview['recipient']['id']=='synthetic-resource-client' and app.grant_preview['max_attempts']==1)
        with patch('jarvis.release_console.messagebox.askyesno',return_value=True):app.export_grant_approve();pump(app)
        grant_id=app.grant_id;check('approved_not_delivered',app.releases.get(GRANT,grant_id)['attempt'] is None)
        app.export_simulate();pump(app);g=app.releases.get(GRANT,grant_id);a=app.releases.get(ATTEMPT,g['attempt'])
        check('exact_synthetic_read_observed_once',a['state']=='returned' and a['events'][-1]['sha256']==e['sha256'])
        app.export_simulate();pump(app)
        check('duplicate_read_refused_in_real_handler',len([a for a in app.releases.list(ATTEMPT) if a['events'][0]['state']=='reserved'])==1 and 'already used' in app.status.get())
        app.export_history();app.export_choice.current(0);app.export_open()
        check('history_inspectable_no_automatic_grant',app.export_id==e['id'] and app.grant_id is None)
        local=json.loads(app.export_view.get('1.0','end-1c'))
        check('original_attribution_inspectable_only_locally',bool(local['local_attribution']) and 'local_attribution' not in json.loads(e['payload']))
        app.export_grant_preview()
        with patch('jarvis.release_console.messagebox.askyesno',return_value=True):app.export_grant_approve();pump(app)
        fresh=app.grant_id;app.resume.withdraw(note['id'])
        with patch.object(root,'clipboard_append',side_effect=AssertionError('no clipboard release')):
            try:app.export_simulate();refused=False
            except GateError:refused=True
        check('withdrawal_refused_before_worker_release',refused and app.releases.get(GRANT,fresh)['attempt'] is None)
        check('no_provider_native_effect',not app.store.db.execute('SELECT 1 FROM requests').fetchone() and app.broker.recent()==[])
        check('worker_lane_idle',not app.busy and app.store.lane.current is None)
        app.close();fixture.store.close();fixture.store=Store(fixture.path)
        root=tk.Tk();root.withdraw();root.report_callback_exception=lambda t,v,b:errors.append(str(v));app=CandidateConsole(root,fixture.store,ROOT);root.update()
        app.selected_project=fixture.orchard;app.refresh_projects();app.export_history();app.export_choice.current(0);app.export_open()
        check('reopen_retains_projection_attempt_and_revokes_authority',app.export_id==e['id'] and app.releases.get(ATTEMPT,a['id'])['state']=='returned' and app.releases.get(GRANT,fresh)['revocation'] is not None)
        check('schema_compatible_after_reopen',inspect_state(fixture.path)['schema']==2)
        check('drafts_not_persisted_implicitly',app.prompt.get('1.0','end-1c')=='')
        app.close();check('no_callback_errors',not errors)
    finally:
        if root:
            try:root.destroy()
            except tk.TclError:pass
        fixture.tearDown();fixture.doCleanups()
    result=dict(passed=all(checks.values()),checks=checks,callback_errors=errors,scope='Actual hidden Tk and worker callback verification; disposable exact architecture fixture; no external transport/model/native/clipboard effect')
    (ROOT/'engineering-evidence/release-ui.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
