"""Supervise one fixed Workbench child and its descendants on Windows."""
import _winapi
import json
import shutil
import time

from .managed_job import OwnedJob
from .state_paths import VerifiedFile


class WorkbenchProcessError(RuntimeError):
    def __init__(self, state, message, files):
        super().__init__(message)
        self.state = state
        self.files = files


def _diagnostics(job_dir, label, log, outcome):
    """Keep the last bounded diagnostic bytes and the first cleanup receipt."""
    files = []
    if log.is_file():
        total = log.stat().st_size
        with log.open('rb') as stream:
            stream.seek(max(0, total - 32768))
            tail = stream.read(32768)
        outcome['combined_log_bytes'] = total
        outcome['retained_tail_bytes'] = len(tail)
        if tail:
            path = job_dir / (label + '-output.log')
            with VerifiedFile(path, create=True) as output:
                output.stream.write(tail)
            files.append(path)
    path = job_dir / (label + '-outcome.json')
    with VerifiedFile(path, create=True) as output:
        output.stream.write(json.dumps(outcome, indent=2).encode('utf-8'))
    return [path, *files]


def run_owned(executable, args, cwd, env, log, job_dir, cancel, *, label, timeout,
              memory_mib, max_log, free_reserve=0, success_codes=(0,)):
    if cancel.is_set():
        raise InterruptedError(label + ' cancelled before launch.')
    job = OwnedJob(limit_mib=memory_mib)
    deadline = time.monotonic() + timeout
    code = None
    drained = False
    state = 'failed'
    issue = ''
    try:
        job.start(executable, args, cwd, env, log)
        while True:
            if code is None and not job.alive():
                code = _winapi.GetExitCodeProcess(job.process)
            drained = code is not None and not job.pids()
            if log.stat().st_size > max_log:
                raise RuntimeError(label + ' exceeded its log allowance.')
            if free_reserve and shutil.disk_usage(cwd).free < free_reserve:
                raise RuntimeError(label + ' reached the free-space reserve.')
            if drained:
                if code not in success_codes:
                    raise RuntimeError(f'{label} exited with code {code}.')
                break
            if cancel.is_set():
                raise InterruptedError(label + ' cancellation requested.')
            if time.monotonic() >= deadline:
                raise TimeoutError(label + ' exceeded its time limit.')
            cancel.wait(0.1)
    except Exception as exc:
        issue = str(exc) or type(exc).__name__
        state = 'cancelled' if isinstance(exc, InterruptedError) else 'failed'
    finally:
        # close() can terminate anything remaining in the job. Only a root
        # exit and empty job observed ABOVE establish natural completion.
        cleanup = job.close()
    outcome = {'executable': str(executable), 'natural_root_exit': code,
               'tree_drained_before_cleanup': drained, 'cleanup': cleanup}
    if not cleanup.get('verified'):
        state = 'unknown'
        issue = (issue + ' ' + label + ' process cleanup could not be verified.').strip()
    if issue:
        outcome.update(outcome=state, detail=issue)
        files = _diagnostics(job_dir, label, log, outcome)
        raise WorkbenchProcessError(state, issue, files)
    outcome['outcome'] = 'complete'
    return outcome
