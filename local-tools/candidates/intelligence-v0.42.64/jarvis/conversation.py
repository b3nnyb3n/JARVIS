"""UI-independent review, reservation and dispatch contract for public turns."""
from dataclasses import dataclass
import json,time
from .state import canon, require
from .provenance import validate_markers


@dataclass(frozen=True)
class Review:
    session: str
    slot: str
    question: str
    context_wire: str
    body_wire: str
    omitted: int

    @property
    def body(self):
        return json.loads(self.body_wire)


@dataclass(frozen=True)
class Dispatch:
    session: str
    request: str
    binding: str
    grant: object
    preparation_expires: float | None = None


class ConversationService:
    def __init__(self, store, router):
        self.store = store
        self.router = router
        self.pending = None
        self.prepared = None

    def prepare(self, session, slot, question):
        self.pending = None;self.prepared = None
        validate_markers(self.store, question, session)
        context, omitted = self.store.context(session, question, slot)
        body = self.router.prepare(slot, question, context)
        self.pending = Review(session, slot, question, canon(context), canon(body), omitted)
        return self.pending

    def prepare_bound(self, preparations, bound, observation, *, admission_seconds=30):
        self.abandon()
        require(preparations.store is self.store,'Preparation belongs to another Store')
        d,expiry=preparations.execution_review(bound,observation,admission_seconds=admission_seconds)
        try:
            review=self.prepare(d['session'],d['slot'],d['question'])
            require(review.context_wire=='[]' and review.body==d['body'],'Prepared request differs from actual outgoing request')
        except Exception:
            self.abandon();raise
        self.prepared=(preparations,d,expiry)
        return review

    def abandon(self):
        self.pending = None
        self.prepared = None

    def start(self, review, *, approved):
        require(approved is True and review is self.pending, 'exact conversation approval required')
        self.pending = None  # Never reuse a review after a failed start.
        prepared=self.prepared;self.prepared=None
        if prepared is not None:
            service,d,expiry=prepared
            require(time.monotonic()<expiry,'Prepared evidence review expired; observe and review again')
            service.recheck_execution(d)
        validate_markers(self.store, review.question, review.session)
        context = self.store.context(review.session, review.question, review.slot)[0]
        require(canon(context) == review.context_wire, 'stale conversation context')
        require(canon(self.router.prepare(review.slot, review.question, context)) == review.body_wire, 'reviewed provider payload changed')
        rid, binding = self.store.reserve(review.session, review.slot, review.question, context,
                                          prepared_request=None if prepared is None else d['id'])
        try:
            extra={} if prepared is None else {'preparation_expires':expiry}
            grant = self.router.approve(review.slot, review.session, rid, binding, review.body, public_confirmed=True,**extra)
            self.store.start(rid, binding)
        except Exception:
            # A known preparation failure cannot have dispatched a provider call.
            if self.store.request(rid)['state'] == 'pending':
                self.store.start(rid, binding)
                self.store.finish(rid, binding, {'status': 'blocked', 'reason': 'Approval changed before dispatch.'})
            raise
        return Dispatch(review.session, rid, binding, grant,None if prepared is None else expiry)

    def execute(self, dispatch):
        # Worker thread: no SQLite or UI access. All state commits are on owner thread.
        require(dispatch.preparation_expires is None or time.monotonic()<dispatch.preparation_expires,'Prepared evidence expired before dispatch; no request issued')
        return self.router.send(dispatch.grant, dispatch.session, dispatch.request, dispatch.binding)
