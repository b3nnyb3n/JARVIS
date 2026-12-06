"""Return a Workbench job to the originating conversation on the Tk/Store thread."""
import json
from queue import Empty
import re
from threading import Event, Thread
import tkinter as tk
from tkinter import filedialog, ttk
from tkinter.scrolledtext import ScrolledText

from .combined_jobs import CombinedJobs, PREFIX, validate_record
from .combined_workbench import CAPABILITIES
from . import conversation_search as search
from . import conversation_reports as reports
from . import terminal_capture as terminal_tools
from .network_reports import SNAPSHOT, DNS, CAPTURE, EXPORT, TCP, NAMES, TYPES, brief, run_report
from .network_tools import NetworkPanel, endpoint
from .saved_results import SavedResults
from .match_reply import MatchReply
from .state import require
from .workbench_process import WorkbenchProcessError

CAPABILITY = 'network.report'
MARKER = '[JARVIS network evidence '


def evidence(text):
    return isinstance(text, str) and (MARKER in text or text.startswith(reports.MARKER))


def scope(app):
    return app.session, getattr(app, 'selected_project', None) or app.projects.bound(app.session)


class ConversationNetworkPanel(NetworkPanel):
    def __init__(self, parent, app):
        super().__init__(parent, app.activation)
        self.app = app
        self.jobs = CombinedJobs(app.store, app.store.path.parent/'workbench-jobs')
        self.active = None
        self.scope_key = None
        self.search_viewer = None
        self.saved_results = SavedResults(self)
        self.match_reply = MatchReply(self)
        self.worker_report = run_report
        anchor = self.output.master if self.output.master.master is self else self.output
        # Pack above the existing report output, leaving all original controls in place.
        box = ttk.Frame(self)
        box.pack(fill='x', before=anchor, pady=4)
        for label in (SNAPSHOT, CAPTURE, EXPORT):
            button = ttk.Button(box, text=label, command=lambda n=label:self.start(n))
            button.pack(side='left', padx=(0,5))
            self.tools[label] = button
        dnsbar = ttk.Frame(self)
        dnsbar.pack(fill='x', before=anchor)
        ttk.Label(dnsbar, text='DNS name').pack(side='left')
        self.query = ttk.Entry(dnsbar, width=32)
        self.query.pack(side='left', padx=5)
        self.qtype = ttk.Combobox(dnsbar, values=TYPES, state='readonly', width=6)
        self.qtype.current(0)
        self.qtype.pack(side='left')
        self.tools[DNS] = ttk.Button(dnsbar, text='Look up DNS', command=lambda:self.start(DNS))
        self.tools[DNS].pack(side='left', padx=5)
        ttk.Label(self,text='Reports return to this conversation. Select Toolkit export to bring in a saved NETworkManager report.').pack(anchor='w', before=anchor)
        self.status.set('Choose a diagnostic to return its result to Conversation.')

    def inputs(self, label):
        if label == TCP:
            h, p = endpoint(self.host.get(), self.port.get())
            return dict(host=h, port=str(p))
        if label == DNS:
            host = self.query.get().strip()
            require(bool(host), 'Enter a DNS name.')
            return dict(host=host, type=self.qtype.get())
        if label in (CAPTURE, EXPORT):
            filters = [('Saved packet captures', '*.pcap *.pcapng')] if label == CAPTURE else [('Saved network report', '*.csv *.xml *.json')]
            path = filedialog.askopenfilename(parent=self, title='Select '+label.lower(), filetypes=filters)
            return dict(file=path) if path else None
        return {}

    def start(self, label, literal=None, *, path=None, reviewed=None, question='', drive='', terminal=None):
        """Run an operator-selected local report on the existing job lane."""
        if self.running:
            self.app.status.set('A report is already running.')
            return False
        try:
            file_search = label == search.LABEL
            windows = label in reports.FILES
            require(file_search or windows or label in NAMES, 'Unknown report.')
            if file_search and path is None:
                self.app.status.set(self.app.file_search.stage(literal))
                return False
            require(not self.app.busy and self.jobs.store.lane.current is None, 'Finish the current operation first.')
            session, project = scope(self.app)
            if windows:
                self.activation.check_windows_report(label)
                require(self.app.store.session(session)['mode'] == 'public', 'Open a public conversation for Windows reports.')
                values = dict(question=question, drive=drive)
                if label == terminal_tools.KEY:
                    require(isinstance(terminal, terminal_tools.Submission), 'Enter the command in the Terminal form.')
                    values = terminal.inputs(self.app)
                if label == 'windows.git':
                    from .knowledge import public_path
                    origin = search.binding(self.app)
                    search.check_scope(self.app, origin)
                    if path is None:
                        path = filedialog.askdirectory(parent=self.app.root, mustexist=True,
                            title='Choose a public local Git repository for its staged paths')
                    if not path:
                        return False
                    search.check_scope(self.app, origin)
                    root = public_path(path)
                    require(root.is_dir(), 'Choose the root folder of a public local Git repository.')
                    values['repository'] = str(root)
            elif file_search:
                origin = search.binding(self.app)
                search.check_scope(self.app, origin)
                search.validate_literal(literal)
                source = search.read_public(path, extensions=search.SEARCH_TYPES)
                require(reviewed is None or (reviewed.path, reviewed.digest) == (source.path, source.digest),
                        'The selected file changed. Browse to review the new version.')
                search.check_scope(self.app, origin)
                values = dict(file=str(source.path), literal=literal, source_sha256=source.digest)
            else:
                self.activation.check_operator_tools()
                values = self.inputs(label)
                if values is None:
                    return False
            require((session, project) == scope(self.app), 'Conversation changed during selection.')
            capability = label if windows else search.CAPABILITY if file_search else CAPABILITY
            title = CAPABILITIES[label].title if windows else label
            job = self.jobs.start(session,capability,dict(values, report=title, project=project))
        except (ValueError, OSError, RuntimeError) as exc:
            self.status.set(str(exc))
            self.app.status.set(str(exc))
            if label == search.LABEL:
                self.app.file_search.notice.set(str(exc))
            return False
        directory = self.jobs.workspace(job)
        self.active, self.running = job, True
        cancel = self.cancel = Event()
        for button in self.tools.values():
            button.configure(state='disabled')
        self.status.set(title+' · running')
        self.app.status.set(title+' · running')
        release = self.activation.release
        def work():
            try:
                if label == terminal_tools.KEY:
                    summary, files = terminal_tools.run(values, directory, cancel)
                elif windows:
                    summary, files = reports.run(label, directory, cancel, drive, repository=values.get('repository'))
                elif file_search:
                    summary, files = search.numbered_matches(source, literal, directory, cancel)
                else:
                    summary, files = self.worker_report(label, values, release, directory, cancel)
                outcome = ('complete', summary, files)
            except WorkbenchProcessError as exc:
                outcome = (exc.state, str(exc), exc.files)
            except InterruptedError as exc:
                outcome = ('cancelled', str(exc), [])
            except Exception as exc:
                outcome = ('failed', brief(str(exc) or type(exc).__name__), [])
            self.results.put(outcome)
        try:
            Thread(target=work, daemon=True, name='jarvis-conversation-report').start()
        except RuntimeError as exc:
            self.results.put(('failed', str(exc), []))
        self.after(50, self.poll)
        if file_search or windows:
            if file_search:
                self.app.file_search.notice.set('Searching ' + source.path.name)
            self.app.show_page('Command')
            self.app.render()
        return True

    def stop_search(self, key):
        job = self.active
        if (self.running and job and job['id'] == key
                and (job['capability'] == search.CAPABILITY or job['capability'] in reports.FILES)
                and scope(self.app) == (job['session'], job['inputs']['project'])):
            self.cancel.set()
            notice = 'Cancellation requested for ' + job['inputs']['report'] + '.'
            if job['capability'] == search.CAPABILITY:
                self.app.file_search.notice.set(notice)
            self.app.status.set(notice)
            self.app.render()

    def poll(self):
        try:
            state, summary, files = self.results.get_nowait()
        except Empty:
            self.after(70, self.poll)
            return
        job = self.active
        try:
            self.jobs.finish(job['id'], state, summary, files)
        except Exception as exc:
            self.status.set('Could not retain the report: '+str(exc))
            self.app.status.set(self.status.get())
            self.active = None
            self.running = False
            return  # Leave the outstanding Store lease for normal restart recovery.
        self.active, self.running = None, False
        for button in self.tools.values():
            button.configure(state='normal')
        self.app.file_search.sync()
        if scope(self.app) == (job['session'], job['inputs']['project']):
            if job['capability'] == CAPABILITY:
                self.display(summary)
                self.status.set(job['inputs']['report']+' · '+state)
                if self.app.page == 'Knowledge' and self.app.work_book.select() == str(self):
                    self.app.show_page('Command')
            elif job['capability'] == search.CAPABILITY:
                self.app.file_search.notice.set(state.capitalize() + ' · ' + summary.split('\n',1)[0])
            self.app.render()
            self.saved_results.refresh_if_open()
            self.app.status.set(job['inputs']['report']+' · '+state+' in this conversation.')

    def display(self, text):
        self.output.configure(state='normal')
        self.output.delete('1.0','end')
        self.output.insert('1.0',text)
        self.output.configure(state='disabled')

    def sync(self):
        current = scope(self.app)
        self.match_reply.working.sync()
        selected = self.match_reply.selection
        if selected and (selected.origin != search.binding(self.app) or selected.slot != self.app.slot()):
            self.match_reply.clear()
        if self.scope_key != current:
            self.scope_key = current
            self.saved_results.close()
            if self.search_viewer and self.search_viewer.winfo_exists():
                self.search_viewer.destroy()
            self.display('')
            self.query.delete(0, 'end')
            self.host.delete(0, 'end')
            self.port.delete(0, 'end')
            self.status.set('Choose a diagnostic to return its result to Conversation.')

    def history(self, *, limit=24, offset=0, key=None):
        session, project = scope(self.app)
        keys = [CAPABILITY, search.CAPABILITY, *reports.FILES]
        source_jobs = self.jobs.store.db.execute(
            """SELECT 1 FROM settings WHERE key LIKE ? AND json_extract(value,'$.session')=?
               AND json_extract(value,'$.inputs.project') IS ? AND json_extract(value,'$.capability') IN (?,?) LIMIT 1""",
            (PREFIX+'%', session, project, search.CAPABILITY, 'windows.git')).fetchone()
        if source_jobs:
            try:
                search.check_scope(self.app, search.binding(self.app))
            except (ValueError, OSError, RuntimeError):
                keys.remove(search.CAPABILITY)
                keys.remove('windows.git')
        try:
            terminal_tools.check_scope(self.app, search.binding(self.app))
            keys.append('delegation.result')
        except (ValueError, OSError, RuntimeError):
            keys.remove(terminal_tools.KEY)
        marks = ','.join('?' for _ in keys)
        statement = f"""SELECT key,value FROM settings WHERE key LIKE ? AND json_extract(value,'$.capability') IN ({marks})
               AND json_extract(value,'$.inputs.report') IS NOT NULL
               AND json_extract(value,'$.session')=? AND json_extract(value,'$.inputs.project') IS ?"""
        args = [PREFIX+'%', *keys, session, project]
        if key is not None:
            statement += ' AND key=?'
            args.append(PREFIX+key)
        rows = self.jobs.store.db.execute(statement+' ORDER BY rowid DESC LIMIT ? OFFSET ?', (*args, limit, offset))
        return [validate_record(self.jobs.store.db, k, json.loads(v)) for k,v in rows]

    def render(self):
        self.sync()
        chat = self.app.chat
        jobs = self.history()
        if not jobs:
            return
        requests = self.jobs.store.history(self.app.session)
        chat.configure(state='normal')
        for job in reversed(jobs):
            following = next((r for r in requests if r['created'] > job['started']), None)
            at = 'request_'+following['id'] if following else 'end-1c'
            if following:
                # Keep each card in order ahead of the later model reply, including on reopen.
                chat.mark_gravity(at, 'right')
            label = job['inputs']['report']
            question = job['inputs'].get('question')
            if question and job['capability'] in reports.FILES:
                chat.insert(at, '\nYOU\n', 'you')
                chat.insert(at, question + '\n', 'body')
            if job['capability'] == search.CAPABILITY:
                chat.insert(at, '\nFILE SEARCH · '+job['inputs']['literal']+' · '+job['state']+'\n','brain')
                chat.insert(at, (job['summary'] or 'Searching…')+'\n','body')
                actions = [('View matching lines', self.full), ('Use in reply', self.match_reply.open),
                           ('Discuss this result', self.discuss)] if job['state'] == 'complete' else []
                if self.active and self.active['id'] == job['id'] and not self.cancel.is_set():
                    actions = [('Cancel search', self.stop_search)]
            else:
                group = 'DELEGATION' if job['capability']=='delegation.result' else 'WINDOWS' if job['capability'] in reports.FILES else 'NETWORK'
                chat.insert(at, '\n'+group+' · '+label+' · '+job['state']+' · '+job['started'][:19]+' UTC\n', 'brain')
                chat.insert(at, (job['summary'] or 'Diagnostic in progress.')+'\n', 'body')
                actions = ([('View full result', self.full), ('Discuss this result', self.discuss)]
                           if job['state'] == 'complete' and job['artifacts'] else [])
                if group=='DELEGATION':
                    try:
                        from .delegation import projection
                        service=self.app.delegation.service
                        state=projection(service.task(job['inputs']['task']))
                        eligible=(not (state['conflict'] or state['stopped'] or state['plan_hold']) and
                                  state['result'] and state['result']['digest']==job['inputs']['result_digest'])
                    except (AttributeError, KeyError, ValueError, RuntimeError):
                        eligible=False
                    if not eligible:
                        chat.insert(at,'Historical delivery. Check Task delegation for its current status.\n','body')
                        actions=[('View full result',self.full)]
                if job['capability'] in reports.FILES and self.active and self.active['id'] == job['id'] and not self.cancel.is_set():
                    actions = [('Cancel report', self.stop_search)]
            if actions:
                for title, action in actions:
                    tag = title.replace(' ','_')+job['id']
                    chat.insert(at, title, tag)
                    chat.tag_configure(tag, underline=True, foreground='#4da3d9')
                    if not chat.tk.call(chat._w, 'tag', 'bind', tag, '<Button-1>'):
                        chat.tag_bind(tag,'<Button-1>',lambda event, fn=action, key=job['id']:fn(key))
                    chat.insert(at,'    ')
                chat.insert(at,'\n')
            if following:
                chat.mark_gravity(at, 'left')
        chat.configure(state='disabled')
        chat.see('end')

    def selected(self, key):
        job = next((j for j in self.history(key=key, limit=1) if j['state']=='complete'), None)
        require(job is not None,'Choose a completed report from this conversation.')
        return job

    def full(self, key):
        try:
            job = self.selected(key)
            text = reports.read_output(self.jobs, job, full=True)
        except (RuntimeError, OSError, StopIteration, ValueError) as exc:
            self.app.status.set('Could not open result: '+str(exc))
            return
        if self.search_viewer and self.search_viewer.winfo_exists():
            self.search_viewer.destroy()
        parent = self.saved_results.window or self.app.root
        win = tk.Toplevel(parent)
        win.transient(parent)
        self.search_viewer = win
        win.title(job['inputs']['report']+' | JARVIS result')
        win.geometry('890x580')
        if job['capability'] == search.CAPABILITY:
            ttk.Button(win, text='Select lines to use in reply', command=lambda:self.match_reply.open(key)).pack(anchor='w')
        body = ScrolledText(win, wrap='none')
        body.pack(fill='both', expand=True)
        body.insert('1.0',text)
        body.configure(state='disabled')
        win.lift()

    def report_draft(self, job, slot, question):
        from .state import question_bytes_limit
        if job['capability'] in reports.FILES:
            self.activation.check_windows_report(job['capability'])
        if job['capability']=='delegation.result':
            from .delegation import projection
            task=self.app.delegation.service.task(job['inputs']['task'])
            require(task['offer']['return_target']==self.app.delegation.service.origin(),'Return belongs to another scope.')
            state=projection(task)
            require(not (state['conflict'] or state['plan_hold'] or state['stopped']),'This return requires reconciliation. Inspect Delegation evidence.')
            require(state['result'] and state['result']['digest']==job['inputs']['result_digest'],
                    'A newer return is available. Select its result in this conversation.')
        content = reports.read_output(self.jobs, job)
        draft = reports.make_evidence(job, slot, question, content)
        require(len(draft.encode('utf-8')) <= question_bytes_limit(self.jobs.store.session(self.app.session)['mode'], slot),
                'Shorten your question to leave room for the saved report.')
        return draft

    def preview(self, draft):
        self.app.show_page('Command')
        self.app.prompt.delete('1.0','end')
        self.app.prompt.insert('1.0', draft)
        self.app.update_context()
        self.app.status.set('Review the excerpt. Send shares it with the selected model.')
        self.app.prompt.focus_set()

    def discuss(self, key):
        try:
            job = self.selected(key)
            prompt = self.app.prompt
            previous = prompt.get('1.0','end-1c').strip()
            require(not self.app.busy, 'Finish the current request first.')
            require(not evidence(previous),'A report is already in the draft.')
            if job['capability'] != CAPABILITY:
                self.preview(self.report_draft(job, self.app.slot(), previous or 'What stands out in this result?'))
                return True
            intro = MARKER+job['id'][:12]+'] '+job['inputs']['report']+'\n'
            question = previous or 'What stands out in this result?'
            from .state import question_bytes_limit
            budget = min(1000, question_bytes_limit(self.jobs.store.session(self.app.session)['mode'], self.app.slot()))
            remaining = budget-len((intro+'\n\n'+question).encode())
            require(remaining >= 120,'Shorten the draft to leave room for the report.')
            draft = intro+brief(job['summary'],remaining)+'\n\n'+question
            self.preview(draft)
            return True
        except (ValueError, OSError, RuntimeError) as exc:
            self.app.status.set(str(exc))
            return False

    def followup_question(self, question, slot):
        """Resolve a reference only within the current chat/project. Never rerun the report."""
        if question.startswith(reports.MARKER):
            fields = reports.unpack(question)
            require(fields is not None, 'Reopen Discuss this result for a fresh excerpt.')
            key, reviewed_slot, _, asked = fields
            require(slot == reviewed_slot, 'The model changed. Choose Discuss this result again for this model.')
            job = self.selected(key)
            draft = self.report_draft(job, slot, asked)
            if draft != question:
                self.preview(draft)
                self.app.status.set('The excerpt was updated from the saved report. Review it before sending.')
                return None
            return draft
        kind = reports.followup_kind(question)
        immediate = not kind and re.match(r'^(?:what|which|when|where|who|why|how|did|does|is|was|are|were|explain|summari[sz]e)\b',
                                          reports.normalized(question))
        if not (kind or immediate):
            return question
        jobs = self.history()
        if not jobs or jobs[0]['capability'] == CAPABILITY:
            return question
        job = jobs[0]
        key = job['capability']
        if immediate:
            if key not in (terminal_tools.KEY,'delegation.result') or job['state'] != 'complete':
                return question
            later = self.jobs.store.db.execute('SELECT 1 FROM requests WHERE session_id=? AND created>=? LIMIT 1',
                                                (job['session'], job['ended'])).fetchone()
            if later:
                return question
            kind = key
        if kind == 'status':
            if key not in ('windows.services', 'windows.processes'):
                return question
        elif kind not in ('last', key):
            return question
        require(job['state'] == 'complete', 'This report has no completed result to discuss.')
        draft = self.report_draft(job, slot, question)
        if slot not in reports.LOCAL_CHAT:
            self.preview(draft)
            return None
        return draft

    def command(self, question):
        text = question.strip()
        delegate=re.fullmatch(r'(?:delegate(?: a)? task|task delegation|open task delegation)(?:\s*:\s*(.+))?',text,re.I|re.S)
        if delegate:
            self.app.open_delegation(delegate[1])
            if not delegate[1] or self.app.delegation.objective.get('1.0','end-1c')==delegate[1]:
                self.app.prompt.delete('1.0','end')
            return True
        if reports.normalized(text) in ('run a command', 'open terminal', 'open the terminal'):
            self.app.prompt.delete('1.0','end')
            self.app.command_form.open()
            return True
        if reports.normalized(text) in ('saved results', 'show saved results', 'show my saved results', 'open saved results'):
            self.app.prompt.delete('1.0','end')
            self.saved_results.open()
            return True
        report = reports.report_command(text)
        if report:
            key, argument = report
            source = {'path':argument or None} if key == 'windows.git' else {'drive':argument}
            if self.start(key, question=text, **source):
                self.app.prompt.delete('1.0','end')
            return True
        named = search.named_search(text)
        if named:
            path, literal = named
            if self.start(search.LABEL, literal, path=path):
                self.app.prompt.delete('1.0','end')
            return True
        match = re.fullmatch(r'find text in a file(?:\s*:\s*(.*))?', text, re.I | re.S)
        if match:
            if self.start(search.LABEL, match[1] or None):
                self.app.prompt.delete('1.0','end')
            return True
        label = {'network snapshot':SNAPSHOT, 'show my network connections':SNAPSHOT,
                 'analyze saved capture':CAPTURE, 'analyse saved capture':CAPTURE,
                 'import network report':EXPORT}.get(text.casefold())
        match = re.fullmatch(r'dns\s+(\S+)(?:\s+([A-Za-z]+))?',text,re.I)
        if text.casefold().startswith('dns ') and (not match or (match[2] or 'A').upper() not in TYPES):
            self.app.status.set('Use dns <name> and one record type: '+', '.join(TYPES))
            return True
        if match and (match[2] or 'A').upper() in TYPES:
            label = DNS
            self.query.delete(0,'end')
            self.query.insert(0, match[1])
            self.qtype.set((match[2] or 'A').upper())
        if label is None:
            return False
        if self.start(label):
            self.app.prompt.delete('1.0','end')
        return True
