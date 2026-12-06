"""Plain-language presentation of existing contracts and recorded outcomes."""
from .intelligence import ROUTES
from .multi import ALL_LABELS

def preparation_hold(slot):
    if slot in ROUTES:return None
    allowed=', '.join(ALL_LABELS.get(key,key) for key in ROUTES)
    return (ALL_LABELS.get(slot,slot)+' has no admitted request-preparation route in this candidate. '
            'Preparation is held. Choose a supported model explicitly in Conversation context ('+allowed+
            '), then preview and stage fresh context. The saved context, draft and model preference are preserved; no model is loaded.')

def outcome_text(status):
    messages={
        'prepared_not_authorized':'Not sent. Preparation is saved, but no execution is authorized or recorded.',
        'pending':'Request reserved; no completed result is recorded. Do not submit it again.',
        'running':'Execution is recorded as running; no completed result is available. Do not submit it again.',
        'cancel_requested':'Stopping was requested; the outcome is still unresolved. Do not assume the underlying operation stopped.',
        'complete':'A completed response is recorded. This does not complete the task or independently verify the answer.',
        'incomplete':'An incomplete response is recorded. It is not a completed answer; no automatic retry.',
        'refusal':'A refusal is recorded. No completed answer; no automatic retry.',
        'cancelled':'The recorded result was cancelled/discarded. This does not prove an underlying effect was undone.',
        'unknown':'Outcome unknown. Stop and preserve the evidence; no retry or clearing without an accepted reconciliation decision.',
        'blocked':'The request is recorded as blocked. Inspect its reason; no completed result or automatic retry.'}
    return messages.get(status,'Unrecognized recorded outcome; inspect the retained evidence before taking action.')

def preparation_status(outcome):
    p=outcome['preparation']
    return ('Saved preparation: '+p['id']+'\nRecorded outcome: '+outcome_text(outcome['status'])+
            '\nLive sending remains held in this review application. A separate exact activation decision and fresh runtime checks are required.'+
            '\nNext: review its task link, inspect an existing outcome, or return to Start here to continue later. Unsent draft edits are separate from this saved record.')

def task_status(report):
    lines=['Saved task decision: '+report['recorded_task_state']+'. Execution and task completion are separate.',
           'Saved request links: '+str(len(report['links']))+'.']
    for row in report['links']:
        lines.append(row['preparation']['id'][:8]+': '+outcome_text(row['status'])+
                     ('' if row['decision_is_current'] else ' Linked to an earlier task decision.'))
    if not report['links']:lines.append('Next: prepare a request, then enter a reason and review/save its task link. No link has been saved yet.')
    else:lines.append('You can close and resume these saved records later. No request is sent by inspecting them.')
    return '\n'.join(lines)
