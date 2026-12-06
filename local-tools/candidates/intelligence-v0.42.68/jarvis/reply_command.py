"""Offer the installed example command alongside its originating catalogue reply."""
from tkinter import ttk

from .model_commands import commands
from .skills_conversation import request_advisory
from .workspace_assistant import packet


DRAFT_COMMANDS = frozenset({
    'windows.version', 'windows.tools', 'windows.processes', 'windows.services',
    'windows.report', 'projects.search_sources',
})


def example(row):
    if row['state'] != 'complete' or not row['answer']:
        return None
    request = packet(row['question'])
    if request is None:
        return None
    workspace = request['w']
    reference = workspace.get('reference')
    if not isinstance(reference, dict) or workspace.get('cmd') not in (1, 2):
        return None
    ids = reference.get('ids')
    if not isinstance(ids, list) or not ids or not isinstance(ids[0], str) or ids[0] not in DRAFT_COMMANDS:
        return None
    return commands()[ids[0]]['command']


def stage(app, session, request_id):
    if session != app.session:
        app.status.set('Open the original conversation to use its command.')
        return
    row = app.store.request(request_id)
    command = example(row)
    if row['session_id'] != session or not command or request_advisory(app.store, request_id):
        app.status.set('This reply has no available command.')
        return
    if app.busy or app.store.lane.current is not None:
        app.status.set('Finish the current operation before using this command.')
        return
    if app.prompt.get('1.0', 'end-1c') or app.network_tab.match_reply.selection:
        app.status.set('Finish or clear the current draft and selected evidence first.')
        return
    if app.conversation_image.blocks_text():
        return
    app.prompt.insert('1.0', command)
    app.update_context()
    app.prompt.focus_set()
    app.status.set('Command in draft. Review or edit it, then choose Send.')


def offer(app, row):
    command = example(row)
    if not command or request_advisory(app.store, row['id']):
        return
    session, request_id = row['session_id'], row['id']
    button = ttk.Button(app.chat, text='Use command · ' + command,
                        name='use_command_' + request_id,
                        command=lambda: stage(app, session, request_id))
    app.chat.window_create('end', window=button, padx=2, pady=3)
    app.chat.insert('end', '\n')
