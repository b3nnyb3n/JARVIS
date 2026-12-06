"""Isolated candidate review entry point; never opens normal runtime state.

Real adapters remain implemented in their original modules. Deployment and
native qualification are separate owner decisions, unavailable in this launcher.
"""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import tkinter as tk
from . import VERSION

from .account_console import AccountConsole
from .project_console import ProjectWorkspace
from .app import safe_root, single_instance
from .interop import OPERATIONS
from .multi import ACCOUNT, LOCAL, ALL_LABELS, Router
from .registered_local import RegisteredQwen27, SLOT, HOLD as QWEN27_HOLD, registration
from .state import GateError, Store

HOLD = 'Candidate review: live execution awaits independent acceptance and deployment.'


def held(*args, **kwargs):
    raise GateError(HOLD)


class HeldAdapter:
    preflight = staticmethod(held)
    execute = staticmethod(held)
    send = staticmethod(held)


class HeldVoice:
    begin = staticmethod(held)
    def stop(self):
        return False


class ReviewRouter(Router):
    def prepare(self, slot, *args):
        raise GateError(QWEN27_HOLD if slot == SLOT else HOLD)


def review_router(release=None):
    local = {slot: HeldAdapter() for slot in LOCAL}
    if release is not None: local[SLOT] = RegisteredQwen27(release)
    router = ReviewRouter(local, cloud=HeldAdapter(),
                    account={slot: HeldAdapter() for slot in ACCOUNT})
    router.set_account_limit(0)
    return router


class IntegratedConsole(ProjectWorkspace,AccountConsole):
    """Shared presentation and persistence for review and operational profiles."""
    display_labels = ALL_LABELS
    brain_order = ("public-codex", "public-qwen4", SLOT, "public-gemini", "public-venice", "public-gpt", "public-llama7")

    def __init__(self, root, store, router, release, **kwargs):
        self._session_drafts={}
        super().__init__(root, store, router, release, **kwargs)
        self.build_projects()
        preference=store.db.execute("SELECT value FROM settings WHERE key='ui:preferred_brain'").fetchone()
        slot=json.loads(preference[0]) if preference else 'public-codex'
        if slot in self.display_labels:self.choose_brain(slot)

    def _remember_draft(self):
        if self.session is not None and hasattr(self,'prompt'):
            self._session_drafts[self.session]=self.prompt.get('1.0','end-1c')

    def _restore_draft(self):
        self.prompt.delete('1.0','end')
        self.prompt.insert('1.0',self._session_drafts.get(self.session,''))
        if hasattr(self,'context_status'):self.update_context()

    def refresh_sessions(self,session):
        self._remember_draft();super().refresh_sessions(session);self._restore_draft()

    def select_session(self,event=None):
        if self.busy:return
        self._remember_draft();super().select_session(event);self._restore_draft()

    def choose_brain(self,slot):
        if self.busy:return
        super().choose_brain(slot)
        if hasattr(self,'projects') and self.slot()==slot:
            with self.store.tx():self.store.db.execute("INSERT INTO settings VALUES('ui:preferred_brain',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(slot),))

    def close(self):
        if not self.busy:
            if hasattr(self,'releases') and not self.releases.closed:self.releases.close()
            # Destroying widgets alone leaves scheduled Tcl callbacks behind
            # when another workspace is opened in the same interpreter.
            for token in self.root.tk.call('after', 'info'):
                self.root.tk.call('after', 'cancel', token)
        super().close()


class CandidateConsole(IntegratedConsole):
    def __init__(self, root, store, release):
        operations = {key: replace(spec, handler=held) for key, spec in OPERATIONS.items()}
        super().__init__(root, store, review_router(release), release, operations=operations,
                         monitor=False, voiceio=HeldVoice(), fetch=held,
                         approve_operation=lambda plan: False, approve_batch=lambda plan: False,
                         capture_confirm=lambda: False)
        root.title('J.A.R.V.I.S. v'+VERSION+' | ISOLATED CANDIDATE REVIEW')
        self.phase_set('READY / EXECUTION HELD')
        self.status.set('Ready for public project work and model selection. Inference, capture and native execution remain held.')
        self.local_notice.set(HOLD)

    def refresh_status(self):
        super().refresh_status()
        for slot, value in self.brain_states.items():
            value.set("ACQUIRED / NOT QUALIFIED" if slot == SLOT else "EXECUTION HELD")
        status = (QWEN27_HOLD if self.slot() == SLOT else
                  "Prior bounded result accepted; new inference held." if self.slot() in ("public-qwen4", "public-codex") else
                  "Implemented; current execution remains held.")
        self.readiness.set(self.display_labels[self.slot()] + "\n" + status)

    def check(self):
        if self.busy:return
        if self.slot() != SLOT:
            self.status.set("Candidate ready. Live provider checks remain held.");return
        try:
            data = registration(self.release)
            self.status.set(QWEN27_HOLD + " Model: " + data["model"])
        except GateError as exc:self.status.set(str(exc))

    def key_dialog(self, slot):
        self.status.set('Candidate review does not accept provider credentials.')

    def limit_dialog(self):
        self.status.set(HOLD)

    def account_limit(self):
        self.status.set(HOLD)

    def run_native(self):
        self.status.set(HOLD)
        return False

    def start_command(self, cmd, *, clear=False):
        self.status.set(HOLD)
        return False


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--smoke', action='store_true', help='Open hidden candidate widgets and close without dispatch')
    parser.add_argument('--state-root', type=Path, help='Explicit new/disposable review directory under this candidate only')
    args = parser.parse_args(argv)
    release = Path(__file__).resolve().parents[1]
    from .state_paths import absolute
    requested = absolute(args.state_root or release / 'review-state')
    if requested != release/'review-state' and not requested.is_relative_to(release/'review-sandboxes'):
        raise GateError('Use this candidate review-state or review-sandboxes only')
    folder = safe_root(requested)
    with single_instance(folder / 'instance.lock'):
        store = Store(folder / 'conversation.sqlite3')
        try:
            root = tk.Tk()
            if args.smoke:
                root.withdraw()
            app = CandidateConsole(root, store, release)
            if args.smoke:
                root.update_idletasks()
                print(json.dumps({'candidate_smoke': True, 'pages': list(app.pages),
                                  'brains': len(app.brain_buttons), 'state': str(store.path),
                                  'native_or_provider_dispatches': 0}))
                app.close()
            else:
                root.mainloop()
        finally:
            store.close()
    return 0


if __name__ == '__main__':
    try:raise SystemExit(main())
    except (GateError, OSError) as exc:
        print('JARVIS startup held: ' + str(exc));raise SystemExit(2)
