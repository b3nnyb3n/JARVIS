"""Fixed Windows reports and attributed, read-only report questions in Conversation."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

from .state import require
from .state_paths import VerifiedFile
from .terminal_capture import KEY as TERMINAL, RESULT_FILE


FILES = {
    TERMINAL: RESULT_FILE,
    'windows.report': 'windows/disk-report.json',
    'windows.processes': 'windows/processes.json',
    'windows.services': 'windows/services.json',
    'windows.version': 'windows/version.txt',
    'windows.tools': 'windows/tools.json',
    'windows.git': 'windows/git.json',
}
LOCAL_CHAT = {'public-qwen4', 'public-qwen9'}
# Keep the existing evidence namespace so an older daily reader also omits these
# turns after a model switch. The displayed report title identifies the actual tool.
MARKER = '[JARVIS network evidence report/v2 '
HEADER = re.compile(re.escape(MARKER) + r'([a-f0-9]{32}) (public-[a-z0-9-]+)\]\n')
QUESTION = '\n\nQuestion: '
SELECTED_MATCHES = 'Selected matches from '


def normalized(text):
    text = ' '.join(text.strip().casefold().replace('’', "'").split()).rstrip(' .!?')
    return re.sub(r'^(?:hey jarvis[, ]+|jarvis[, ]+)?(?:please |can you |could you )?', '', text)


def drive_letter(text):
    match = re.search(r'\b([a-z]):(?:\\)?(?=\s|$|[?.!,])|\b([a-z])(?:\s+drive)\b|\bdrive\s+([a-z])\b', text, re.I)
    return next(part.upper() + ':' for part in match.groups() if part) if match else ''


def report_command(text):
    """Only positively identified, read-only owner requests enter the tool lane."""
    if len(text) > 2048 or '\n' in text or '\r' in text:
        return None
    git = re.fullmatch(
        r"(?:please\s+)?(?:(?:show(?: me)?|list|check|what are)\s+(?:(?:the|my)\s+)?)?"
        r"(?:git staged changes|staged git changes|staged changes|what(?: is|'s) staged)"
        r"(?:\s+(?:in|for)\s+(.+))?", text.strip().rstrip('?').strip(), re.I)
    if git:
        location = (git[1] or '').strip().translate(str.maketrans({'“':'"', '”':'"'}))
        if len(location) >= 2 and location.startswith('"') and location.endswith('"'):
            location = location[1:-1]
        return 'windows.git', location
    if len(text) > 240:
        return None
    query = normalized(text)
    prefix = r"^(?:show(?: me)?|list|check|get|give me|what is|what's) (?:all )?(?:(?:my|the|this|current|installed) )?"
    subject = re.sub(prefix, '', query)
    # The drive filters the existing fixed-volume report. No user text enters a shell.
    drive = drive_letter(query)
    location = r"(?:(?:on|for) (?:(?:my|the|this) )?(?:drive [a-z]:?|[a-z](?::\\?| drive)|pc|computer|drives?))?"
    disk_question = r"how much (?:free |available |remaining )?(?:disk )?space(?: (?:do i have(?: left)?|is(?: (?:free|left|available|remaining))?|remains))?"
    disk_title = r"(?:windows disk report|disk (?:space(?: report)?|usage|report)|free (?:disk )?space|drive space)"
    if re.fullmatch(rf"(?:{disk_question}|{disk_title})\s*{location}", subject):
        return 'windows.report', drive
    if re.fullmatch(r'(?:(?:running|local|windows|active|all) )*(?:processes|process list)', subject) or re.fullmatch(
            r'(?:what|which) processes are (?:currently )?running(?: on (?:my|this) (?:pc|computer))?', query):
        return 'windows.processes', ''
    if re.fullmatch(r'(?:(?:the )?status of (?:my |the )?)?(?:(?:all|local|windows) )*(?:services(?: and their (?:states|status))?|service (?:status|states))', subject):
        return 'windows.services', ''
    if subject in ('windows version', 'version of windows', 'windows build') or re.fullmatch(
            r'(?:what|which) (?:version of windows|windows version) (?:am i (?:running|using|on)|do i have|is (?:installed|this))', query):
        return 'windows.version', ''
    if subject in ('windows tool inventory', 'windows tools', 'registered tools', 'installed windows tools') or re.fullmatch(
            r'(?:which|what) (?:windows |registered )?tools (?:are (?:installed|available)|do i have)(?: on (?:this|my) pc)?', query):
        return 'windows.tools', ''
    return None


def followup_kind(text):
    if len(text) > 300 or '\n' in text:
        return None
    q = normalized(text)
    if (re.match(r"^(?:what|which|why|how|did|does|was|is|explain|summari[sz]e|interpret|tell me)\b", q)
            and re.search(r"\b(?:command|terminal|exit code|stdout|stderr)\b", q)):
        return TERMINAL
    if re.fullmatch(r'(?:which|what) (?:files|paths) (?:are|were) staged|how many (?:files|paths) (?:are|were) staged', q):
        return 'windows.git'
    if re.fullmatch(r'(?:is|was) [\w. +#-]{1,80} (?:installed|available)|which (?:tools|ones) (?:are|were) (?:missing|unavailable)', q):
        return 'windows.tools'
    if re.fullmatch(r'(?:what (?:percentage|percent|fraction)|how much)(?: of (?:the |my )?(?:disk|drive|space|capacity|[a-z]:))? (?:is|was) (?:still )?(?:free|available|used)(?: on (?:drive )?[a-z]:?)?', q):
        return 'windows.report'
    if re.fullmatch(r'(?:what do (?:those|these|the) (?:matching )?(?:lines|matches) (?:mean|say|show)|(?:explain|discuss|summari[sz]e|interpret|compare|count) (?:those|these|the|my) (?:matching lines|matches|search results|lines))', q):
        return 'windows.search'
    if re.fullmatch(r'(?:is|was) [\w.$ -]{1,100} (?:service )?(?:running|stopped)(?: in (?:the|that) (?:report|list))?', q):
        return 'status'
    if re.fullmatch(r'(?:(?:explain|discuss|summari[sz]e|interpret|read) (?:that|this|the|my last|the last) (?:report|result|output|list)|what (?:does|did) (?:that|this|the) (?:report|result|output) (?:mean|say|show)|what stands out in (?:that|this|the) (?:report|result)|how many (?:were|are) (?:there|running|stopped))', q):
        return 'last'
    return None


def read_output(jobs, job, *,full=False):
    key = job['capability']
    name = FILES.get(key, 'search/matching-lines.txt' if key == 'windows.search' else 'result.json')
    if key=='delegation.result':
        name='full-return.json' if full else 'summary.txt'
    artifact = next((a for a in job['artifacts'] if a['name'] == name), None)
    require(artifact is not None, 'The saved result is missing.')
    if key=='delegation.result':
        require(artifact['bytes'] <= (256*1024 if full else 1024),'Delegation result exceeds its display limit.')
    path = jobs.workspace(job) / name
    require(path == Path(artifact['path']), 'Unexpected saved result path.')
    if key in FILES or key == 'windows.search':
        limit = 256 * 1024 if key == 'windows.search' else 16 * 1024 * 1024
        require(0 <= artifact['bytes'] <= limit, 'The saved result exceeds its display limit.')
    with VerifiedFile(path) as opened:
        raw = opened.stream.read(artifact['bytes'] + 1)
        opened.check()
    require(len(raw) == artifact['bytes'] and hashlib.sha256(raw).hexdigest() == artifact['sha256'],
            'The saved result changed. No excerpt was used.')
    return raw.decode('oem' if key == 'windows.version' else 'utf-8', errors='strict')


def windows_summary(key, content, *, drive='', question=''):
    if key == TERMINAL:
        header, divider, output = content.partition('\nOutput:\n')
        from .network_reports import brief
        if question and len(output.encode('utf-8')) > 500:
            words = set(re.findall(r'[\w.-]{3,}', question.casefold())) - {
                'the', 'was', 'what', 'were', 'which', 'show', 'that', 'this', 'give', 'did',
                'command', 'output', 'terminal', 'from', 'please', 'does', 'there', 'mean'}
            matches = [line for line in output.splitlines() if words.intersection(re.findall(r'[\w.-]+', line.casefold()))]
            if matches:
                output = '\n'.join(matches)
        return brief(header, 240) + divider + output.rstrip()
    if key == 'windows.version':
        return content.strip()
    rows = json.loads(content)
    if key == 'windows.tools':
        available = sum(row['available'] for row in rows)
        lines = [f'{available} of {len(rows)} registered Windows tools available.']
        query = question.casefold()
        names = [row for row in rows if any(re.search(r'\b' + re.escape(name.casefold()) + r'\b', query)
                                            for name in (row['key'], row['name']))]
        if not names and re.fullmatch(r'(?:is|was) .+ (?:installed|available)', normalized(question)):
            return lines[0] + ' That name is outside this registered tool inventory.'
        if 'missing' in query or 'unavailable' in query:
            names = [row for row in rows if not row['available']]
            if not names:
                return lines[0] + ' All registered tools were found.'
        for row in names or rows:
            lines.append(f"{row['name']} — {'available' if row['available'] else 'unavailable'}")
        return '\n'.join(lines)
    if key == 'windows.git':
        if not rows:
            return 'No staged changes.'
        states = {'A':'Added', 'D':'Deleted', 'M':'Modified', 'T':'Type changed', 'U':'Unmerged', 'X':'Unknown'}
        lines = [f"{len(rows)} staged {'path' if len(rows) == 1 else 'paths'}."]
        for row in rows[:10]:
            name = row['path']
            if not name.isprintable():
                name = json.dumps(name, ensure_ascii=True)
            lines.append(f"{states[row['change']]} · {name}")
        if len(rows) > 10:
            lines.append('First 10 shown. View full result for the rest.')
        return '\n'.join(lines)
    if key == 'windows.report':
        wanted = drive_letter(question) or drive
        chosen = [row for row in rows if not wanted or row['drive'].rstrip('\\').upper() == wanted]
        if not chosen:
            return f'{wanted} is absent from this report.' if wanted else 'No ready fixed volumes were found.'
        lines = []
        for row in chosen:
            total, free = row['bytes'], row['free']
            letter = row['drive'].rstrip('\\')
            percent = f'{free / total:.2%} free' if total else 'percentage unavailable'
            lines.append(f'{letter} {free / 2**30:,.2f} GiB free of {total / 2**30:,.2f} GiB ({percent}).')
        return '\n'.join(lines)
    if key == 'windows.services':
        counts = Counter(row['state'] for row in rows)
        title = f'{len(rows)} services' + (': ' + ', '.join(f'{n} {state.lower()}' for state, n in sorted(counts.items())) if counts else '') + '.'
    else:
        title = f'{len(rows)} running processes.'
    # Prefer exact names mentioned in a follow-up, even outside the first screenful.
    tokens = set(re.findall(r'[\w.$-]+', question.casefold()))
    named = [r for r in rows if r['name'].casefold() in tokens or
             (key == 'windows.processes' and str(r['pid']) in tokens)]
    selected = named or rows
    lines = [title]
    for row in selected[:10]:
        lines.append(f"{row['name']} — {row['state']}" if key == 'windows.services'
                     else f"{row['name']} (PID {row['pid']})")
    if len(selected) > 10:
        lines.append(f'Showing 10 of {len(selected)}. The full list is saved.')
    return '\n'.join(lines)


def run(key, directory, cancel, drive, *, repository=None):
    from .combined_windows import run_windows
    from .windows_recipes import run_recipe
    if key in ('windows.report', 'windows.version'):
        _, files = run_windows(key, None, directory, cancel)
    else:
        require(key in ('windows.processes', 'windows.services', 'windows.tools', 'windows.git'), 'Unknown Windows report.')
        if key == 'windows.git':
            from .knowledge import public_path
            repository = public_path(repository)
        _, files = run_recipe(key, repository, directory, cancel)
    path = directory / FILES[key]
    require(path in files, 'Windows did not return the requested report.')
    return windows_summary(key, path.read_text(encoding='oem' if key == 'windows.version' else 'utf-8'),
                           drive=drive), files


def unpack(text):
    if not isinstance(text, str):
        return None
    header = HEADER.match(text)
    if header:
        excerpt, separator, question = text[header.end():].partition(QUESTION)
        if separator and question.strip():
            return header[1], header[2], excerpt, question
    return None


def make_evidence(job, slot, question, content):
    from .network_reports import brief
    if job['capability'] in FILES:
        excerpt = windows_summary(job['capability'], content, drive=job['inputs'].get('drive', ''),
                                  question=question)
    else:
        excerpt = '\n'.join(line.rstrip() for line in content.splitlines())
    # Prefixing every data line keeps literal file text out of the question delimiter.
    lines = '\n'.join('| ' + line for line in brief(excerpt, 660).splitlines())
    return (f"{MARKER}{job['id']} {slot}]\n{job['inputs']['report']} at {job['started'][:19]} UTC. "
            f"Recorded data:\n{lines}{QUESTION}{question}")
