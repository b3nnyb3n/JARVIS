"""Real Tk proposal/review, late-policy-change refusal and receipt visibility."""
import json,sys,time
from pathlib import Path
import tkinter as tk
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
from test_workbench import Workbench,ROOT
from policy_fixture import reviewed
from jarvis.candidate import CandidateConsole
from jarvis.project_policy import head
from jarvis.snapshots import logical_fingerprint
from jarvis.state import Store

def main():
    f=Workbench();f.setUp();app=None;checks={};errors=[]
    def check(name,value):
        checks[name]=bool(value)
        if not value:raise AssertionError(name)
    def pump():
        until=time.monotonic()+10
        while app.project_job:
            root.update();time.sleep(.01)
            if time.monotonic()>until:raise AssertionError('worker timeout')
        root.update()
    try:
        root=tk.Tk();root.withdraw();root.report_callback_exception=lambda t,v,b:errors.append(str(v))
        app=CandidateConsole(root,f.store,ROOT);root.update()
        project=app.projects.create('Policy workflow')['id'];app.selected_project=project;app.refresh_projects();app.open_work_tab('Project rules');root.update()
        check('missing_policy_visible_and_no_auto_creation','missing' in app.policy_status.get() and app.policies.get(project) is None)
        app.policy_switches['task_context'].set(True);app.policy_reason.set('Allow synthetic task preparation')
        before=logical_fingerprint(f.store.db);app.preview_policy()
        check('preview_is_read_only',before==logical_fingerprint(f.store.db) and 'unsaved proposal' in app.policy_view.get('1.0','end-1c'))
        app.propose_policy();proposal=head(app.policies.get(project))
        app.start_objective.set('Synthetic task');app.start_next.set('Review public example');app.start_create_task();task=app.task_id
        check('proposal_does_not_enable_context',app.project_action(app.task_context_preview) is False and app.project_job is None and 'Project policy' in app.status.get())
        app.open_work_tab('Project rules');root.update();app.policy_switches['reviewed_notes'].set(True);before=logical_fingerprint(f.store.db)
        check('edited_controls_cannot_review_saved_proposal',app.project_action(app.review_policy) is False and before==logical_fingerprint(f.store.db))
        app.refresh_policy()
        with patch('jarvis.policy_console.messagebox.askyesno',return_value=False):app.review_policy()
        check('declined_review_remains_proposed',head(app.policies.get(project))==proposal)
        with patch('jarvis.policy_console.messagebox.askyesno',return_value=True):app.review_policy()
        check('exact_review_activates_only_selected_context',app.policies.describe(project)['status']=='reviewed' and not app.policies.describe(project)['rules']['reviewed_notes'])
        app.open_work_tab(app.task_page);app.task_load(task);app.task_model.set('public-qwen27');app.task_save();app.task_context_preview();pump()
        preview=json.loads(app.task_view.get('1.0','end-1c'))
        check('task_preview_displays_reviewed_policy_binding',preview['policy_binding']==head(app.policies.get(project)))
        app.task_stage();pump()
        check('reviewed_task_stages_without_model_load',app.page=='Command' and app.slot()=='public-qwen27' and app.projects.bound(app.session)==project and 'Synthetic task' in app.prompt.get('1.0','end-1c'))
        app.open_work_tab(app.task_page);before_sessions=len(f.store.sessions());old_session=app.session
        app.task_stage();ident,done,discard,discardable=app.project_job
        def change_then_commit(result):
            reviewed(f.store,project);done(result)
        app.project_job=(ident,change_then_commit,discard,discardable);pump()
        check('policy_change_before_commit_refuses_without_new_session',len(f.store.sessions())==before_sessions and app.session==old_session and 'policy changed' in app.status.get())
        app.open_work_tab('Project rules');root.update();app.policy_switches['task_context'].set(False);app.policy_reason.set('Suspend task context');app.propose_policy()
        check('new_proposal_suspends_previous_review',app.policies.describe(project)['status']=='proposed' and app.project_action(app.task_context_preview) is False)
        before=logical_fingerprint(f.store.db);app.inspect_policy_copies()
        check('known_copy_report_unknown_total_and_no_scan_claim','Total copies: unknown' in app.policy_view.get('1.0','end-1c') and logical_fingerprint(f.store.db)==before)
        app.selected_project=f.harbour;app.refresh_projects()
        check('project_switch_rejects_stale_policy_editor',app.project_action(app.propose_policy) is False)
        app.refresh_policy();app.set_busy(True);before=logical_fingerprint(f.store.db);app.project_action(app.propose_policy);app.set_busy(False)
        check('policy_ui_respects_busy_lane',before==logical_fingerprint(f.store.db))
        saved=app.policies.get(project);app.close();app=None;f.store.close();f.store=Store(f.path)
        root=tk.Tk();root.withdraw();root.report_callback_exception=lambda t,v,b:errors.append(str(v));app=CandidateConsole(root,f.store,ROOT);root.update()
        check('restart_retains_proposed_policy_without_auto_review',app.policies.get(project)==saved)
        check('no_execution_or_fabricated_completion',not f.effects and not app.broker.recent() and f.store.db.execute('SELECT count(*) FROM requests').fetchone()[0]==0)
        app.close();app=None;check('no_callback_errors',not errors)
    finally:
        if app:app.close()
        f.tearDown();f.doCleanups()
    report=dict(passed=all(checks.values()),checks=checks,callback_errors=errors,scope='Actual hidden Tk controls and existing source workers; synthetic state only')
    (ROOT/'engineering-evidence/policy-ui.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
