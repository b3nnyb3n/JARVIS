"""Offline entry point for the combined Workbench in the full PC application."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import time
import tkinter as tk

from . import VERSION
from .composition import open_state, prepare
from .spoken import SpokenConsole
from .state import GateError, require
from .state_paths import directory


class PreviewActivation:
    def __init__(self, release, state_folder, manifest_hash):
        self.release = release
        self.plan = prepare(release, 'local-assistant')
        require(self.plan['manifest_sha256'] == manifest_hash, 'Preview package identity changed')
        folder = directory(state_folder)
        require(folder.parent == release / 'review-sandboxes', 'Preview state must be isolated')
        self.plan.update(profile='combined-preview', providers=[], native_operations=[],
                         state=str(folder / 'conversation.sqlite3'), scope='Local combined Workbench preview',
                         account_attempt_ceiling=0, status='OFFLINE_PREVIEW')
        self.acceptance = {'purpose': 'Isolated preview with zero live execution allowance'}

    def check(self, *, provider=None, operation=None):
        if provider is not None or operation is not None:
            raise GateError('Live requests and native dispatch are held in this preview.')
        return True

    check_runtime = check


class PreviewConsole(SpokenConsole):
    notice = 'Preview workspace. Local workspace commands are available. Model requests, microphone and playback are held.'

    def __init__(self, root, store, activation):
        super().__init__(root, store, activation, provider_factories={})
        external_links = {'Open official provider settings', 'Open existing receiving-instruction reference',
                          'Open established Writer conversation (no dispatch)'}
        widgets = list(root.winfo_children())
        while widgets:
            widget = widgets.pop()
            widgets.extend(widget.winfo_children())
            if widget.winfo_class() == 'TButton' and str(widget.cget('text')) in external_links:
                widget.configure(command=self.held, state='disabled')
        self.auto.set(False)
        self.local_notice.set(self.notice)
        self.status.set(self.notice)
        root.title('JARVIS ' + VERSION + ' | Combined Workbench preview')
        self.update_route_controls()

    def update_route_controls(self):
        super().update_route_controls()
        if hasattr(self, 'send_btn'):
            self.send_btn.configure(text='Run workspace request')
        for name in ('mic_btn', 'speak_btn', 'auto_box', 'provider_link', 'voice_style_box'):
            widget = getattr(self, name, None)
            if widget is not None:
                widget.configure(state='disabled')

    def refresh_status(self):
        super().refresh_status()
        self.readiness.set(self.notice)
        for status in self.brain_states.values():
            status.set('EXECUTION HELD')

    def check_audio(self):
        # SpokenConsole schedules a readiness callback even on an offline launch.
        return None

    def activate_model(self):
        if not self.busy:
            self.choose_brain(self.preview_slot or self.slot())
            self.show_page('Command')
            self.status.set(self.notice)

    def held(self, *args, **kwargs):
        self.status.set(self.notice)
        return False

    listen = speech = check = account_limit = open_gemini = open_selected_provider = open_model_folder = held


def show(release, folder, manifest_hash, *, smoke):
    activation = PreviewActivation(release, folder, manifest_hash)
    with open_state(activation) as store:
        root = tk.Tk()
        if smoke:
            root.withdraw()
        app = PreviewConsole(root, store, activation)
        app.capabilities_btn.invoke()
        if smoke:
            app.combined.window.withdraw()
            forms = ('creative.realvis.prepare', 'creative.realvis.img2img.prepare', 'exchange.import', 'windows.tools')
            for capability in forms:
                app.combined.stage(capability)
                app.combined.window.withdraw()
                require(app.combined._key() == capability, 'Unexpected selected form for ' + capability)
                require(str(app.combined.run_button.cget('state')) == 'normal', 'Unavailable form: ' + capability)
            app.combined.stage('windows.cmd')
            app.combined.window.withdraw()
            app.combined.text.insert('1.0', 'ver')
            app.combined.run_button.invoke()
            deadline = time.monotonic() + 10
            while app.combined.active and time.monotonic() < deadline:
                root.update()
                time.sleep(0.01)
            rows = app.combined.jobs.recent(app.session, limit=1)
            require(rows and rows[0]['capability'] == 'windows.cmd' and rows[0]['state'] == 'complete',
                    'Command review record was not saved: ' + app.combined.status.get())
            artifact = next(x for x in rows[0]['artifacts'] if x['name'] == 'command-review.json')
            review = json.loads(Path(artifact['path']).read_bytes())
            require(review['text'] == 'ver' and review['submitted'] is False and review['execution'] == 'held',
                    'Unexpected command submission or changed review text')
            app.combined._close_panel()
            app.choose_brain('public-qwen9')
            app.conversation_image.button.invoke()
            require(app.conversation_image.window is not None, 'Conversation image review did not open')
            app.conversation_image.window.withdraw()
            require(app.conversation_image.widget.reviewed() is None, 'Unexpected image attached on startup')
            root.update_idletasks()
            require(not app.router.local and not app.router.account and app.router.account_remaining == 0,
                    'Preview has an unexpected provider route')
            require(Path(store.path) == folder / 'conversation.sqlite3', 'Preview opened an unexpected Store')
            require(bool(app.session) and not store.history(app.session), 'Expected a fresh preview session')
            require(str(app.mic_btn.cget('state')) == 'disabled', 'Preview microphone control is enabled')
            app.close()
            return
        root.mainloop()


def run(release, manifest_hash, *, smoke=False):
    sandboxes = directory(release / 'review-sandboxes', create=True)
    if smoke:
        with TemporaryDirectory(prefix='smoke-', dir=sandboxes) as name:
            show(release, Path(name), manifest_hash, smoke=True)
    else:
        show(release, sandboxes / 'combined-workspace', manifest_hash, smoke=False)
