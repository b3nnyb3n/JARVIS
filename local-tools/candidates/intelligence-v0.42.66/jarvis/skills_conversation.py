"""Owner-thread Skills follow-up admission; reuse Store history and review contracts."""
import json

from .skills_history import PREFIX as HISTORY, _get, _first_sensitive, _parent_uses, _unique, _marked
from .skill_trust import PREFIX as TRUST
from .skills_integration import preflight
from .state import require


def reviewed_uses(store, review):
    """Classify only the exact history selected for this immutable review."""
    actual, _, parents = store.context(review.session, review.question, review.slot, with_skill_rows=True)
    require(actual == json.loads(review.context_wire), 'Skills follow-up history changed; review again.')
    direct = preflight(store, review.session, review.slot, review.question)
    inherited = _parent_uses(store.db, parents, _first_sensitive(store.db, review.session))
    return _unique(direct + inherited)


def prepare_turn(app, question, slot, direct_uses, *, input_mode=None):
    """Prepare with the existing service; skill-influenced turns carry no action envelope.

    Explicit owner commands have already taken their existing direct-command path.
    No grants, reservation, workers or effects are introduced here.
    """
    from .network_conversation import evidence
    if direct_uses or evidence(question):
        payload, scope = question, None
    else:
        payload, scope = app.workspace_assistant.envelope(question, slot, input_mode=input_mode)
    review = app.conversation.prepare(app.session, slot, payload)
    uses = reviewed_uses(app.store, review)
    if uses or any(evidence(m.get('content')) for m in json.loads(review.context_wire)):
        # Removing workspace metadata changes the history budget. Classify the new,
        # exact review rather than carrying parents from the discarded envelope.
        from .workspace_assistant import packet
        sealed=packet(payload)
        reference_only=scope is None and sealed is not None and isinstance(sealed['w'].get('reference'),dict)
        if payload != question and not reference_only:
            review = app.conversation.prepare(app.session, slot, question)
            uses = reviewed_uses(app.store, review)
        scope = None
    return review, scope, bool(uses)


def request_advisory(store, request_id):
    """Use durable request lineage, never the currently selected conversation.

    Do not re-evaluate eligibility here: withdrawal/route changes cannot make a
    formerly skill-influenced reply eligible to execute workspace actions.
    """
    row = store.request(request_id)
    from .conversation_reports import MARKER
    if row['question'].startswith(MARKER):
        return True
    history = _get(store.db, HISTORY + request_id)
    direct = _get(store.db, TRUST + 'send:' + request_id)
    return bool((history and history['uses']) or (direct and direct['uses']) or _marked(row['question']))
