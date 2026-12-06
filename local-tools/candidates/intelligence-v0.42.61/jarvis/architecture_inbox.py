"""Addressed Architecture reviews. Only the foreground app owns Store writes."""
from collections import deque
import os
from pathlib import Path
from queue import Empty, Queue
import subprocess
from threading import Thread
from time import monotonic

from .combined_files import read_bytes
from .delegation import ARCH_INBOX, DIRECT_TEST_CHAT, TEST_CATEGORY, LIMIT, PREFIX, Returns, bounded, display_summary, projection, review_offer, sha
from . import testing_browser
from .manual_return_admission import _json
from .state import require
from .state_paths import directory


class ArchitectureInbox(Returns):
    route = ARCH_INBOX

    def _gate(self):
        super()._gate()
        require(self.app.activation.permit.get('architecture_inbox_v1') is True,
                'Live Architecture review is disabled.')

    def request(self, key, category, mode, objective):
        self._gate()
        bounded(objective, 4000)
        origin = self.origin()
        if self.get('task', key) is None:
            self.grant(category, mode, 1)
        task = self.reserve(key, origin, category, mode, objective)
        require(task, 'There is already an outstanding review in this scope.')
        return self.export(key, reconcile=self.folder(task).exists())

    def record(self, key, kind, message):
        with self.store.tx():
            task = self.task(key)
            require(review_offer(task)['route'] == self.route, 'Unexpected notification destination.')
            if kind == 'NOTIFY_ATTEMPT':
                prior=[e['kind'] for e in task['events'] if e['kind'].startswith('NOTIF')]
                require(not prior or prior[-1]=='NOTIFY_HELD','Existing or uncertain notification. No replay.')
            self._event(task, kind, {'detail': message}, self.route['participant']+' notification')

    def pending(self):
        rows = self.store.db.execute(
            """SELECT key FROM settings WHERE key GLOB ? AND json_extract(value,'$.offer.route.adapter')=?
               ORDER BY rowid""", (PREFIX+'task:*', self.route['adapter']))
        result = []
        for (name,) in rows:
            key = name.rsplit(':',1)[1]
            state = projection(self.task(key))
            if state['exported'] and not (state['delivery'] or state['conflict'] or state['stopped']):
                result.append(key)
        return result

    def inspect_reply(self, key):
        self._gate()
        task = self.task(key)
        state = projection(task)
        if review_offer(task)!=task['offer']:
            if state['stopped'] or state['conflict'] or state['plan_hold']:
                return 'retained'
            if state['delivery']:
                return 'delivered'
            from .testing_chat_return import collect
            return 'delivered' if collect(self,key) else 'pending'
        if state['result'] and not (state['stopped'] or state['conflict'] or state['plan_hold']):
            return 'delivered' if self.deliver(key) else 'pending'
        path = directory(self.folder(task))/'reply.json'
        if not path.is_file():
            return 'waiting'
        raw = read_bytes(path, LIMIT)
        digest = sha(raw)
        seen={e['kind'] for e in task['events']
              if e['data'].get('raw_digest',e['data'].get('digest')) == digest}
        if seen.intersection(('QUARANTINE','CONFLICT','LATE')):
            return 'retained'
        if 'SUMMARY_MISSING' in seen:
            try:
                display_summary(_json(raw).get('summary'),allow_excerpt=True)
            except (RuntimeError,ValueError):
                return 'retained'
        outcome = self.accept(key, raw, mailbox=True)
        if outcome in ('validated', 'duplicate'):
            state = projection(self.task(key))
            if state['result'] and not (state['conflict'] or state['stopped'] or state['plan_hold']):
                return 'delivered' if self.deliver(key) else 'pending'
        return outcome


def notify(folder):
    message = (f'JARVIS Windows has sent Architecture Jarvis a public review. Please start the review now. '
               f'Using Desktop Commander Local, read request.json and return-template.json in {folder}. '
               'Follow the objective and return instructions in request.json. Save the completed template as '
               'reply.tmp in that folder and rename it to reply.json. Reply here with your disposition and the '
               'attempt ID too. If the local connector is unavailable, return the filled JSON in this chat. '
               'This request is for an independent review only.')
    env = {k:v for k,v in os.environ.items() if k.upper() in
           ('SYSTEMROOT','WINDIR','SYSTEMDRIVE','USERPROFILE','TEMP','TMP','PATH','PSMODULEPATH','LOCALAPPDATA','APPDATA')}
    env['JARVIS_ARCH_NOTICE'] = message
    shell = Path(os.environ['LOCALAPPDATA'])/'Microsoft/WindowsApps/pwsh.exe'
    script = Path(__file__).with_name('architecture_notify.ps1')
    try:
        run = subprocess.run([str(shell),'-NoLogo','-NoProfile','-NonInteractive','-File',str(script)],
                             env=env, capture_output=True, timeout=30, creationflags=subprocess.CREATE_NO_WINDOW)
    except (OSError,subprocess.TimeoutExpired):
        return 'NOTIFY_UNKNOWN','Browser delivery unconfirmed. Inspect the original attempt before notifying again.'
    status = run.stdout.decode('utf-8','replace').strip()
    if run.returncode == 0 and status == 'INVOKED':
        return 'NOTIFICATION_SENT','Send was invoked in the verified Architecture chat. Awaiting its response.'
    if status in ('NOT_SENT','NO_EMPTY_TARGET'):
        return 'NOTIFY_HELD','Request is in the Architecture inbox. Browser notification was unavailable.'
    return 'NOTIFY_UNKNOWN','Browser delivery unconfirmed. The request remains in the Architecture inbox.'


class DirectTestingInbox(ArchitectureInbox):
    route = DIRECT_TEST_CHAT

    def _gate(self):
        Returns._gate(self)
        require(self.app.activation.permit.get('testing_chat_review_thread')==self.route['thread_id'],
                'Direct reviews to this testing chat are disabled.')

    def observed(self,key,answer,*,access=None,restoration=None):
        self._gate()
        with self.store.tx():
            task=self.task(key)
            offer=task['offer']
            require(offer['route']==self.route,'Unexpected direct review recipient.')
            event=next((e for e in task['events'] if e['kind']=='BROWSER_REPLY_OBSERVED'),None)
            if event is None:
                raw=testing_browser.reply_bytes(offer,answer)
                self._vault(task,raw)
                evidence=dict(raw_digest=sha(raw))
                if access:
                    evidence.update(access=access,restoration=restoration)
                self._event(task,'BROWSER_REPLY_OBSERVED',evidence,
                            'JARVIS Windows testing-chat reader')
            else:
                raw=self.source(task,event['data']['raw_digest'])
        outcome=self.accept(key,raw,browser=True)
        if outcome in ('validated','duplicate'):
            state=projection(self.task(key))
            if not (state['stopped'] or state['conflict'] or state['plan_hold']):
                return self.deliver(key)
        return None


class ReviewMonitor:
    def __init__(self,panel):
        self.panel = panel
        self.service = ArchitectureInbox(panel.app)
        self.testing = DirectTestingInbox(panel.app)
        self.keys = deque(self.service.pending()+self.testing.pending())
        self.in_browser = set()
        self.next_read = {}
        self.events = Queue()
        self.timer = panel.after(1600,self.tick)
        panel.bind('<Destroy>',self.close,add='+')

    def close(self,event):
        if event.widget == self.panel and self.timer:
            self.panel.after_cancel(self.timer)
            self.timer = None

    def send(self,key,objective,*,category=None,mode=None,testing=False):
        s = self.testing if testing else self.service
        if testing:
            require(not any(k!=key for k in s.pending()),'A review in this testing chat is already outstanding.')
            category,mode=TEST_CATEGORY,'Consultation'
        folder = s.request(key,category or self.panel.category.get(),mode or self.panel.mode.get(),objective)
        if key not in self.keys:
            self.keys.append(key)
        if testing:
            self.direct_submit(key)
        else:
            self.notify_once(key,folder)

    def direct_submit(self,key):
        self.testing.record(key,'NOTIFY_ATTEMPT','One direct testing-chat send reserved.')
        self.browser_work(key,'Submit',open_if_missing=True)

    def browser_work(self,key,mode,*,open_if_missing=False):
        if key in self.in_browser:
            return
        offer=self.testing.task(key)['offer']
        self.in_browser.add(key)
        def worker():
            try:
                result=testing_browser.observe(offer,mode,open_if_missing=open_if_missing)
            except Exception:
                result=dict(state='unknown',detail='Browser operation unconfirmed.',answer='')
            self.events.put((key,'BROWSER_'+mode,result))
        Thread(target=worker,daemon=True,name='JARVIS testing chat '+mode).start()

    def browser_result(self,key,mode,result):
        self.in_browser.discard(key)
        state=result['state']
        self.next_read[key]=monotonic()+(12 if state in ('missing','unavailable') else 2)
        if mode=='Submit':
            kind=('NOTIFICATION_SENT' if state in ('submitted','answered') else
                  'NOTIFY_HELD' if state in ('held','missing','unavailable') else 'NOTIFY_UNKNOWN')
            detail=result['detail']
            if result.get('access'):
                detail+=f" Chrome: {result['access']}, {result['restoration']}."
            self.testing.record(key,kind,detail)
        elif state=='missing':
            task=self.testing.task(key)
            current=projection(task)
            if not (current['delivery'] or current['stopped'] or current['conflict'] or current['plan_hold']
                    or any(e['kind']=='READ_WINDOW_RESERVED' for e in task['events'])):
                with self.testing.store.tx():
                    self.testing._event(task,'READ_WINDOW_RESERVED',{},'JARVIS testing-chat reader')
                self.browser_work(key,'Read',open_if_missing=True)
        if state=='answered':
            self.testing.observed(key,result['answer'],access=result.get('access'),restoration=result.get('restoration'))
        if mode=='Submit' or state in ('answered','unavailable','unknown'):
            self.panel.notice.set(result['detail'])

    def inspect_direct(self,key,task):
        state=projection(task)
        if state['delivery']:
            return 'delivered'
        if state['stopped'] or state['conflict'] or state['plan_hold']:
            return 'retained'
        if any(e['kind']=='BROWSER_REPLY_OBSERVED' for e in task['events']):
            return 'delivered' if self.testing.observed(key,'') else 'retained'
        notice=next((e['kind'] for e in reversed(task['events']) if e['kind'].startswith('NOTIF')),None)
        if notice in ('NOTIFY_ATTEMPT','NOTIFICATION_SENT','NOTIFY_UNKNOWN') and monotonic()>=self.next_read.get(key,0):
            self.browser_work(key,'Read')
        return 'waiting'

    def notify_waiting(self,key):
        direct=self.service.task(key)['offer']['route']==DIRECT_TEST_CHAT
        s=self.testing if direct else self.service
        s._gate()
        task=s.task(key)
        state=projection(task)
        require(task['offer']['return_target']==s.origin() and review_offer(task)['route']==s.route,
                'Select an addressed review from this conversation.')
        require(state['exported'] and not (state['result'] or state['stopped'] or state['conflict']),
                'The selected review is no longer awaiting notification.')
        events=[e['kind'] for e in task['events'] if e['kind'].startswith('NOTIF')]
        require(events and events[-1]=='NOTIFY_HELD','Only a proven unsent notification can be retried.')
        grant,decision=s.permission(task['offer']['terms'],reserved=True)
        require(decision=='permitted' and grant['revision']==task['events'][0]['data']['grant']['revision'],
                'The original permission expired or was revoked.')
        folder=s.export(key)
        if direct:
            self.direct_submit(key)
        else:
            self.notify_once(key,folder)

    def notify_once(self,key,folder):
        s=self.service
        s.record(key,'NOTIFY_ATTEMPT','One browser notification reserved for this attempt.')
        def worker():
            try:
                result = notify(folder)
            except Exception:
                result = ('NOTIFY_UNKNOWN','Browser delivery unconfirmed. The original request remains in the inbox.')
            self.events.put((key,*result))
        Thread(target=worker,daemon=True,name='Architecture review notification').start()

    def tick(self):
        self.timer = None
        try:
            while not self.panel.app.busy and self.service.store.lane.current is None:
                try:key,kind,detail = self.events.get_nowait()
                except Empty:break
                if kind.startswith('BROWSER_'):
                    self.browser_result(key,kind[8:],detail)
                else:
                    self.service.record(key,kind,detail)
                    self.panel.notice.set(detail)
                self.panel.refresh()
                if getattr(self.panel.app,'returned_inbox',None):
                    self.panel.app.returned_inbox.refresh()
            if self.keys and not self.panel.app.busy and self.service.store.lane.current is None:
                key = self.keys[0]
                self.keys.rotate(-1)
                task=self.service.task(key)
                outcome=(self.inspect_direct(key,task) if task['offer']['route']==DIRECT_TEST_CHAT
                         else self.service.inspect_reply(key))
                if outcome == 'delivered':
                    self.keys.remove(key)
                    self.next_read.pop(key,None)
                    self.panel.refresh()
                    self.panel.app.render()
                    sender = review_offer(self.service.task(key))['route']['participant']
                    self.panel.notice.set(sender+' reply saved in the originating conversation.')
                elif outcome not in ('waiting','pending','retained'):
                    self.panel.notice.set('Architecture reply: '+outcome)
        except (ValueError,RuntimeError,OSError) as exc:
            self.panel.notice.set(str(exc))
        finally:
            if self.panel.winfo_exists():
                self.timer = self.panel.after(2200,self.tick)
