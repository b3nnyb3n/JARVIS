"""Session-scoped workbench jobs owned by the existing Store and operation lane.

The job dictionary contains id, session, capability, inputs, state, started,
ended, summary and artifacts. Each artifact has name (job-relative), path
(absolute), bytes and sha256. The stored binding covers the immutable request.
Only the owner thread starts or finishes jobs. A worker can use the supplied
job directory and return paths to the owner for admission.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
from pathlib import Path

from .state import canon, fingerprint, now, require, uid
from .state_paths import VerifiedFile, absolute, directory


PREFIX = 'interop:workbench-job:v1:'
SCHEMA = 'jarvis.workbench.job/1'
LANE = 'workbench-job'
TERMINAL = {'complete', 'partial', 'failed', 'cancelled', 'unknown'}
PLAN_KEYS = ('id', 'session', 'capability', 'inputs', 'started')


def _binding(job):
    return fingerprint({name: job[name] for name in PLAN_KEYS})


def validate_record(db, key, job):
    """Check a settings record without accessing user files during Store open."""
    require(isinstance(job, dict) and job.get('schema') == SCHEMA, 'Unsupported workbench job')
    job_id = job.get('id', '')
    require(isinstance(job_id, str) and re.fullmatch('[0-9a-f]{32}', job_id)
            and key == PREFIX + job_id, 'Invalid workbench job identity')
    require(all(isinstance(job.get(k), str) and job[k] for k in ('session', 'capability', 'started')),
            'Invalid workbench job origin')
    require(isinstance(job.get('inputs'), dict) and job.get('binding') == _binding(job),
            'Workbench job request changed')
    require(db.execute('SELECT 1 FROM sessions WHERE id=?', (job['session'],)).fetchone() is not None,
            'Workbench job session missing')
    state = job.get('state')
    require(state == 'started' or state in TERMINAL, 'Unknown workbench job state')
    require((job.get('ended') is None if state == 'started' else isinstance(job.get('ended'), str))
            and isinstance(job.get('summary'), str), 'Invalid workbench job result')
    artifacts = job.get('artifacts')
    require(isinstance(artifacts, list) and (state != 'started' or not artifacts),
            'Invalid workbench artifacts')
    for item in artifacts:
        require(isinstance(item, dict) and set(item) == {'name', 'path', 'sha256', 'bytes'},
                'Invalid workbench artifact')
        require(isinstance(item['name'], str) and isinstance(item['path'], str),
                'Invalid artifact path')
        name, path = Path(item['name']), Path(item['path'])
        require(bool(name.parts) and not name.anchor and '..' not in name.parts
                and path.is_absolute() and '..' not in path.parts
                and path.parts[-len(name.parts)-1:] == (job_id, *name.parts),
                'Artifact outside its workbench job')
        require(type(item['bytes']) is int and item['bytes'] >= 0 and isinstance(item['sha256'], str)
                and re.fullmatch('[a-f0-9]{64}', item['sha256']), 'Invalid artifact identity')
    require(job.get('outcome_hash') == fingerprint([state, job['ended'], job['summary'], artifacts]),
            'Workbench job result changed')
    return job


class CombinedJobs:
    def __init__(self, store, root):
        self.store = store
        self.root = absolute(root)
        self.owner = threading.get_ident()
        require(store.lane.current is None, 'Another operation owns this workspace')
        rows = store.db.execute('SELECT key,value FROM settings WHERE key LIKE ?', (PREFIX + '%',))
        interrupted = []
        for key, value in rows:
            job = validate_record(store.db, key, json.loads(value))
            if job['state'] == 'started':
                interrupted.append(job)
        if interrupted:
            with store.tx():
                for job in interrupted:
                    job.update(state='unknown', ended=now(), summary='Interrupted during the previous session. Inspect the job directory before taking further action.')
                    self._write(job)

    def _owner(self):
        require(threading.get_ident() == self.owner, 'Workbench job updates require the Store owner thread')

    def _write(self, job, *, new=False):
        job['outcome_hash'] = fingerprint([job['state'], job['ended'], job['summary'], job['artifacts']])
        key = PREFIX + job['id']
        validate_record(self.store.db, key, job)
        if new:
            self.store.db.execute('INSERT INTO settings(key,value) VALUES(?,?)', (key, canon(job)))
        else:
            changed = self.store.db.execute('UPDATE settings SET value=? WHERE key=?', (canon(job), key))
            require(changed.rowcount == 1, 'Workbench job missing')

    def workspace(self, job):
        """Return the per-job directory, also usable by a worker without Store access."""
        job_id = job.get('id', '')
        require(isinstance(job_id, str) and re.fullmatch('[0-9a-f]{32}', job_id), 'Invalid job identity')
        return directory(self.root / job_id)

    def start(self, session, capability, inputs):
        self._owner()
        require(capability != 'exchange.import', 'Manual returns require atomic admission.')
        self.store.session(session)
        require(isinstance(capability, str) and capability.strip() and isinstance(inputs, dict),
                'A named capability and input fields are required')
        job = dict(schema=SCHEMA, id=uid(), session=session, capability=capability,
                   inputs=json.loads(canon(inputs)), started=now(), state='started', ended=None,
                   summary='', artifacts=[])
        job['binding'] = _binding(job)
        self.store.lane.claim(job['id'], LANE)
        try:
            directory(self.root, create=True)
            self.workspace(job).mkdir(exist_ok=False)
            with self.store.tx():
                self._write(job, new=True)
        except BaseException:
            self.store.lane.release(job['id'])
            raise
        return job

    def first_manual_answer(self, job):
        """Identify the original acceptance, including pre-admission legacy rows."""
        self._owner()
        if job['capability'] != 'exchange.import' or job['state'] != 'complete':
            return False
        parent = job['inputs'].get('parent_request')
        if not isinstance(parent, str):
            return False
        row = self.store.db.execute(
            "SELECT key FROM settings WHERE key LIKE ? AND json_extract(value,'$.session')=? "
            "AND json_extract(value,'$.capability')='exchange.import' "
            "AND json_extract(value,'$.inputs.parent_request')=? "
            "AND json_extract(value,'$.state') IN ('complete','partial') ORDER BY rowid LIMIT 1",
            (PREFIX + '%', job['session'], parent)).fetchone()
        return row is not None and row[0] == PREFIX + job['id']

    def _artifact(self, base, file):
        path = absolute(base / file)
        require(path.is_relative_to(base) and path != base, 'Output is outside the job directory')
        with VerifiedFile(path) as opened:
            before = os.fstat(opened.stream.fileno())
            digest = hashlib.file_digest(opened.stream, 'sha256').hexdigest()
            after = os.fstat(opened.stream.fileno())
            opened.check()
            require((before.st_size, before.st_mtime_ns) == (after.st_size, after.st_mtime_ns),
                    'Output changed while recording its identity')
        return dict(name=path.relative_to(base).as_posix(), path=str(path), bytes=after.st_size, sha256=digest)

    def finish(self, job_id, state, summary, files):
        self._owner()
        self.store.lane.require_owner(job_id, LANE)
        require(state in TERMINAL and isinstance(summary, str), 'Invalid workbench job outcome')
        key = PREFIX + job_id
        row = self.store.db.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
        require(row is not None, 'Workbench job missing')
        job = validate_record(self.store.db, key, json.loads(row[0]))
        require(job['state'] == 'started', 'Workbench job already finished')
        base = self.workspace(job)
        artifacts = [self._artifact(base, file) for file in files]
        require(len({Path(item['path']) for item in artifacts}) == len(artifacts), 'Duplicate job output')
        job.update(state=state, ended=now(), summary=summary, artifacts=artifacts)
        with self.store.tx():
            self._write(job)
        self.store.lane.release(job_id)
        return job

    def recent(self, session, limit=30):
        self._owner()
        self.store.session(session)
        require(isinstance(limit, int) and limit > 0, 'Expected a positive history limit')
        rows = self.store.db.execute(
            "SELECT key,value FROM settings WHERE key LIKE ? AND json_extract(value,'$.session')=? "
            "ORDER BY rowid DESC LIMIT ?", (PREFIX + '%', session, limit))
        jobs = []
        for key, value in rows:
            job = validate_record(self.store.db, key, json.loads(value))
            for item in job['artifacts']:
                require(absolute(self.root / job['id'] / item['name']) == Path(item['path']),
                        'Artifact belongs to another workspace')
            jobs.append(job)
        return jobs
