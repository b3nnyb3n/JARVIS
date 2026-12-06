"""Ephemeral, exact scope/draft checks shared by reviewed voice UI and tests."""
from .state import require,canon,fingerprint,question_bound
from .projects import Projects
from .project_policy import Policies,head
from .context_preview import MAX_DRAFT

def scope(store,project,session,slot,draft):
    require(project is not None and Projects(store).bound(session)==project,'Select a project bound to this public conversation')
    require(store.session(session)['mode']=='public','Voice review requires a public conversation')
    from .state import PUBLIC_SLOTS
    require(slot in PUBLIC_SLOTS,'Selected model is held for this workflow;27B remains unloaded')
    policy=Policies(store).get(project)
    require(policy is not None and policy['events'][-1]['kind']=='reviewed','Review current project rules first')
    return dict(project=project,session=session,slot=slot,draft=draft,policy_binding=head(policy))

def draft_preview(captured,current,transcript,edited,ticket,*,synthetic=True):
    require(captured==current,'Project, conversation, model, policy or original draft changed; discard and start again')
    require(type(synthetic) is bool,'Voice origin required')
    require(isinstance(edited,str) and edited.strip() and len(edited.encode())<=8192,'Edited transcript is empty or too large')
    combined=current['draft']+('\n' if current['draft'] else '')+edited
    require(len(combined.encode())<=MAX_DRAFT,'Combined draft exceeds1400 UTF-8 bytes; shorten the edited transcript. Nothing truncated.')
    question_bound('public',current['slot'],combined)
    d=dict(schema='jarvis.ephemeral-voice-draft/1',scope=current,ticket=ticket,synthetic=synthetic,original_transcript_sha256=fingerprint(transcript),edited=edited,combined=combined)
    d['binding']=fingerprint(d);return canon(d)
