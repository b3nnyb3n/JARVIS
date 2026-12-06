"""Compare occurrences in the two saved match lists, independently of the live files."""
from collections import defaultdict, deque
from pathlib import Path
import json

from .combined_jobs import PREFIX, validate_record
from . import conversation_reports as reports
from .state import require
from .state_paths import VerifiedFile

from .match_reply import numbered_rows

CAPABILITY = 'windows.search.compare'


def by_id(jobs, job_id):
    key = PREFIX + job_id
    row = jobs.store.db.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
    require(row is not None, 'The saved result is missing.')
    return validate_record(jobs.store.db, key, json.loads(row[0]))


def save(jobs, old, new):
    require(ordered_pair([old, new]) == (old, new), 'Choose the original search and its rerun.')
    workflow = 'search_workflow' in new['inputs']
    preview, full = compare(old, new, reports.read_output(jobs, old), reports.read_output(jobs, new),
                            show_unchanged=workflow)
    inputs = dict(project=old['inputs']['project'], report='Compare file searches',
                  original=old['id'], rerun=new['id'], original_outcome=old['outcome_hash'],
                  rerun_outcome=new['outcome_hash'])
    if workflow:
        inputs['workflow_file'] = Path(new['inputs']['file']).name
    existing = jobs.store.db.execute(
        """SELECT key FROM settings WHERE key LIKE ? AND json_extract(value,'$.capability')=?
           AND json_extract(value,'$.inputs.original')=? AND json_extract(value,'$.inputs.rerun')=?
           AND json_extract(value,'$.state')='complete' LIMIT 1""",
        (PREFIX+'%', CAPABILITY, old['id'], new['id'])).fetchone()
    if existing:
        job = by_id(jobs, existing[0][len(PREFIX):])
        require(job['inputs'] == inputs and reports.read_output(jobs, job) == full,
                'The saved comparison could not be verified.')
    else:
        job = jobs.start(old['session'], CAPABILITY, inputs)
        output = jobs.workspace(job)/'comparison.txt'
        try:
            with VerifiedFile(output, create=True) as target:
                target.stream.write(full.encode('utf-8'))
        except (OSError, ValueError, RuntimeError):
            jobs.finish(job['id'], 'failed', 'Could not save the comparison.', [])
            raise
        job = jobs.finish(job['id'], 'complete', preview, [output])
    return job


def ordered_pair(jobs):
    if len(jobs) != 2 or any(j['capability'] != 'windows.search' or j['state'] != 'complete'
                             or not j['artifacts'] for j in jobs):
        return None
    first, second = jobs
    if first['inputs'].get('repeat_from') == second['id']:
        first, second = second, first
    if (second['inputs'].get('repeat_from') == first['id'] and first['id'] != second['id']
            and first['inputs']['literal'] == second['inputs']['literal']
            and first['session'] == second['session'] and first['inputs']['project'] == second['inputs']['project']):
        return first, second
    return None


def compare(original, rerun, original_text, rerun_text, *, show_unchanged=False):
    old, new = numbered_rows(original_text), numbered_rows(rerun_text)
    # Reserve identical (line, text) pairs before pairing other occurrences of duplicate text.
    same = {n for n, text in old.items() if n in new and new[n] == text}
    unused = defaultdict(deque)
    for n, text in old.items():
        if n not in same:
            unused[text].append(n)
    moved, added = [], []
    paired = set(same)
    for n, text in new.items():
        if n in same:
            continue
        if unused[text]:
            before = unused[text].popleft()
            paired.add(before)
            moved.append(f'{before} → {n}: {text}')
        else:
            added.append(f'{n}: {text}')
    removed = [f'{n}: {text}' for n, text in old.items() if n not in paired]
    old_name, new_name = (Path(j['inputs']['file']).name for j in (original, rerun))
    header = [f'{len(added)} added · {len(removed)} removed · {len(moved)} moved · {len(same)} unchanged',
              f'Original: {old_name} ({len(old)} saved matches)',
              f'Rerun: {new_name} ({len(new)} saved matches)', f'Search text: {original["inputs"]["literal"]}']
    if any(text.startswith('Showing the first ') for text in (original_text, rerun_text)):
        header.append('At least one search reached its match limit. Counts cover the saved matches only.')
    if any(text.startswith('…') or text.endswith('…') for text in (*old.values(), *new.values())):
        header.append('Comparison uses the saved line excerpts.')
    preview, full = header.copy(), header.copy()
    for label, lines in [('Added in the rerun', added), ('Removed from the original match list', removed),
                         ('Moved (original → rerun)', moved)]:
        if lines:
            full.extend(['', label, *lines])
            preview.extend(['', label, *lines[:3]])
            if len(lines) > 3:
                preview.append(f'… {len(lines)-3} more in the full comparison')
    if show_unchanged and same:
        full.extend(['', 'Unchanged at the same line', *(f'{n}: {new[n]}' for n in sorted(same))])
    return '\n'.join(preview), '\n'.join(full)+'\n'
