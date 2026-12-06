"""Retain and cite evidence from one explicitly selected and reviewed PDF page."""
import base64
import hashlib
import json
import re
from pathlib import PurePosixPath

from . import skill_exchange as exchange
from .skills import strict_json
from .state import fingerprint


COMPONENT = 'jarvis.pdf-page-evidence/1'
PENDING = 'jarvis.pdf-page-selection/1'
KIND = 'pdf-page-ocr'
QUALIFIERS = {'raw_ocr':'raw machine OCR', 'owner_corrected':'owner-corrected OCR transcription'}
MAX_TEXT = 6 << 20
MAX_OUT = 128 << 20
HEX = re.compile('[0-9a-f]{64}')
SOURCE = re.compile('S[1-9][0-9]*')
AUTHORING = """
For a selected PDF page, keep the entire PDF and each listed derivative unchanged.
The packet contains the page raster, recognizer details, raw machine OCR, line and
word geometry, and an optional separate owner correction. The OCR covers only
the explicitly selected physical page. Compare the raster with the transcription.
Use the source ID and the exact raw or corrected passage ID in the cited skill.
The source inventory provides both IDs when both transcriptions contain text.
"""


def _check(ok, message):
    if not ok:
        raise ValueError(message)


def _sha(content):
    return hashlib.sha256(content).hexdigest()


def _encoded(data):
    return (json.dumps(data,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode()


def _digest(value):
    return isinstance(value,str) and bool(HEX.fullmatch(value))


def _corrected(text):
    _check(text is None or isinstance(text,str) and text.strip() and len(text.encode())<=MAX_TEXT,
           'An owner correction must be nonempty and at most 6 MiB of UTF-8 text.')
    return text


def _fields(preview, corrected, png):
    details = {k:v for k,v in preview.items() if k not in ('png_base64','raw_text','lines','words')}
    files = {'page.png':png, 'recognition.json':_encoded(details), 'raw-ocr.txt':preview['raw_text'].encode(),
             'geometry.json':_encoded({'lines':preview['lines'],'words':preview['words']})}
    if corrected is not None:
        files['owner-correction.txt'] = corrected.encode()
    return files


def _facts(files):
    return {name:dict(bytes=len(data),sha256=_sha(data)) for name,data in files.items()}


def selection(preview, corrected_text=None):
    """Freeze exactly the reviewed recognizer result and optional owner transcription in memory."""
    from .pdf_worker import validate_result
    png = validate_result(preview, pdf_digest=None)
    corrected = _corrected(corrected_text)
    if corrected == preview['raw_text']:
        corrected = None
    facts = _facts(_fields(preview,corrected,png))
    return dict(schema=PENDING, preview=preview, corrected_text=corrected,
                binding=fingerprint(dict(schema=PENDING,assets=facts)))


def selection_identity(descriptor):
    """Only this digest goes into a reserved authoring selection. Recheck the bytes at export."""
    _check(isinstance(descriptor,dict) and set(descriptor)=={'schema','preview','corrected_text','binding'}
           and descriptor['schema']==PENDING and _digest(descriptor['binding']), 'Invalid PDF page selection.')
    return dict(schema=PENDING,binding=descriptor['binding'])


def is_pdf(record):
    summary = record.get('source_intake') if isinstance(record,dict) else None
    return isinstance(summary,dict) and summary.get('component')==COMPONENT


def _asset_root(source_id, page):
    return f'assets/source-intake/{source_id.lower()}/pdf-page-{page}/'


def _passage_locator(record, summary, kind):
    root = _asset_root(record['id'],summary['page'])
    assets = summary['assets']
    textfile = 'owner-correction.txt' if kind=='owner_corrected' else 'raw-ocr.txt'
    return dict(type=KIND,kind=kind,page=summary['page'],page_count=summary['page_count'],
                source_id=record['id'],source_sha256=record['sha256'],render_sha256=assets[root+'page.png']['sha256'],
                recognition_sha256=assets[root+'recognition.json']['sha256'],geometry_sha256=assets[root+'geometry.json']['sha256'],
                raw_sha256=assets[root+'raw-ocr.txt']['sha256'],text_sha256=assets[root+textfile]['sha256'])


def _id(locator):
    return 'p-'+fingerprint(locator)


def emit(record, descriptor, write, remaining):
    from .pdf_worker import validate_result
    bound = selection_identity(descriptor)
    preview = descriptor['preview']
    png = validate_result(preview, pdf_digest=record['sha256'])
    _check(preview['source_bytes']==record['bytes'], 'Selected PDF size differs from the reviewed original.')
    corrected = _corrected(descriptor['corrected_text'])
    files = _fields(preview,corrected,png)
    facts = _facts(files)
    _check(bound['binding']==fingerprint(dict(schema=PENDING,assets=facts)),
           'PDF page, raw recognition, geometry or owner correction changed after selection.')
    size = sum(f['bytes'] for f in facts.values())
    _check(size<=remaining,'The combined PDF evidence exceeds 128 MiB. Select fewer pages in this packet.')
    root = _asset_root(record['id'],preview['page'])
    summary = dict(component=COMPONENT,extractor_id=record['id'].lower(),source_sha256=record['sha256'],
                   page=preview['page'],page_count=preview['page_count'],status=preview['status'],
                   assets={root+k:v for k,v in facts.items()},passage_ids={})
    for kind,text in [('raw_ocr',preview['raw_text']),('owner_corrected',corrected)]:
        if text and text.strip():
            summary['passage_ids'][kind] = _id(_passage_locator(record,summary,kind))
    summary['passages'] = len(summary['passage_ids'])
    for name, data in files.items():
        write(root+name,data)
    record['source_intake'] = summary
    return size


def check_inventory(record, files, bound):
    summary = record['source_intake']
    _check(bound and SOURCE.fullmatch(record['id']) and PurePosixPath(record.get('path','')).suffix.lower()=='.pdf'
           and set(summary)=={'component','extractor_id','source_sha256','page','page_count','status','assets',
                             'passage_ids','passages'} and summary['component']==COMPONENT
           and summary['extractor_id']==record['id'].lower() and summary['source_sha256']==record['sha256']
           and type(summary['page']) is int and type(summary['page_count']) is int
           and 1<=summary['page']<=summary['page_count'] and summary['status'] in ('recognized','empty'),
           'PDF evidence requires the matching locally issued request and physical page.')
    root = _asset_root(record['id'],summary['page'])
    names = {root+k for k in ('page.png','recognition.json','raw-ocr.txt','geometry.json')}
    assets = summary['assets']
    _check(isinstance(assets,dict) and set(assets) in (names,names|{root+'owner-correction.txt'})
           and {name for name in files if name.startswith('assets/source-intake/'+record['id'].lower()+'/')}==set(assets)
           and all(files.get(name)==facts and isinstance(facts,dict) and type(facts.get('bytes')) is int
                   and facts['bytes']>=0 and _digest(facts.get('sha256')) for name,facts in assets.items()),
           'PDF derived evidence differs from its issued inventory. Check the page image, raw OCR, geometry and owner correction.')
    ids = summary['passage_ids']
    _check(isinstance(ids,dict) and set(ids)<=set(QUALIFIERS) and type(summary['passages']) is int
           and summary['passages']==len(ids) and all(
               (key!='owner_corrected' or root+'owner-correction.txt' in assets)
               and value==_id(_passage_locator(record,summary,key)) for key,value in ids.items()),
           'Invalid PDF transcription identity.')


def _asset(payload, files, member, limit):
    facts = files[member]
    _check(0<=facts['bytes']<=limit, 'PDF evidence asset exceeds bounds.')
    with exchange._open_checked(payload/member) as stream:
        data = stream.read(facts['bytes']+1)
    _check(len(data)==facts['bytes'] and _sha(data)==facts['sha256'], 'Changed PDF evidence asset: '+member)
    return data


def read_page(library, revision, record):
    """Verify the original plus each artifact. Return independent raster, OCR, geometry, and correction."""
    from .pdf_worker import validate_result
    payload, files = exchange._revision(library,revision)
    check_inventory(record,files,True)
    with exchange._open_checked(payload/record['path']) as source:
        _check(exchange._copy_hash(source,None,record['bytes'])==files[record['path']]
               and files[record['path']]['sha256']==record['sha256'], 'Original PDF has changed.')
    summary = record['source_intake']
    root = _asset_root(record['id'],summary['page'])
    metadata = strict_json(_asset(payload,files,root+'recognition.json',MAX_TEXT).decode())
    geometry = strict_json(_asset(payload,files,root+'geometry.json',MAX_TEXT*2).decode())
    raw = _asset(payload,files,root+'raw-ocr.txt',MAX_TEXT).decode()
    png = _asset(payload,files,root+'page.png',24<<20)
    result = dict(metadata, raw_text=raw, lines=geometry['lines'], words=geometry['words'],
                  png_base64=base64.b64encode(png).decode('ascii'))
    validate_result(result,pdf_digest=record['sha256'])
    _check((result['source_bytes'],result['page'],result['page_count'],result['status'])
           ==(record['bytes'],summary['page'],summary['page_count'],summary['status']), 'Wrong OCR page identity.')
    member = root+'owner-correction.txt'
    result['corrected_text'] = _corrected(_asset(payload,files,member,MAX_TEXT).decode()) if member in summary['assets'] else None
    return result


def read_review(library, revision, record):
    result = read_page(library,revision,record)
    summary = record['source_intake']
    rows = []
    for kind,text in [('raw_ocr',result['raw_text']),('owner_corrected',result['corrected_text'])]:
        if text and text.strip():
            locator = _passage_locator(record,summary,kind)
            _check(locator['text_sha256']==_sha(text.encode()) and summary['passage_ids'].get(kind)==_id(locator),
                   'PDF passage differs from the issued text.')
            rows.append(dict(locator,passage_id=_id(locator),text=text))
    _check(len(rows)==summary['passages'],'PDF evidence coverage differs from the issued request.')
    coverage = dict(original=record['path'],source_id=record['id'],status='selected PDF page',
                    reason=f"Physical page {result['page']} of {result['page_count']} supplied OCR evidence.",
                    language=result['language'],ocr_engine=result['ocr_engine'],word_count=len(result['words']),
                    owner_correction=result['corrected_text'] is not None,original_sha256=record['sha256'])
    return coverage,rows,result


def read_bundle(library, revision, record):
    coverage, rows, _ = read_review(library,revision,record)
    return coverage,rows


def evidence_anchor(library, item, record, passage_id, start, end, quote):
    _, rows = read_bundle(library,item['revision'],record)
    row = next((r for r in rows if r['passage_id']==passage_id),None)
    _check(row is not None, 'The chosen PDF passage is absent from the reviewed page evidence.')
    text = row['text']
    _check(type(start) is int and type(end) is int and 0<=start<end<=len(text)
           and text[start:end].strip() and (quote is None or text[start:end]==quote), 'Choose an exact PDF transcription range.')
    locator = {k:v for k,v in row.items() if k!='text'}
    item.update(status='resolved',reason='',start=start,end=end,quote=text[start:end],
                quote_sha256=_sha(text[start:end].encode()),normalization=QUALIFIERS[row['kind']],
                extraction_sha256=row['text_sha256'],derived_locator=locator)
    item['binding'] = fingerprint(item)
    return item


def valid_derived(anchor):
    loc = anchor['derived_locator']
    return (isinstance(loc,dict) and set(loc)=={'type','kind','page','page_count','source_id','source_sha256',
            'render_sha256','recognition_sha256','geometry_sha256','raw_sha256','text_sha256','passage_id'}
            and loc['type']==KIND and loc['kind'] in QUALIFIERS and anchor['normalization']==QUALIFIERS[loc['kind']]
            and anchor['status']=='resolved' and type(loc['page']) is int and type(loc['page_count']) is int
            and 1<=loc['page']<=loc['page_count'] and loc['source_id']==anchor['source_id']
            and anchor['source_sha256']==loc['source_sha256'] and anchor['extraction_sha256']==loc['text_sha256']
            and all(_digest(loc[k]) for k in ('source_sha256','render_sha256','recognition_sha256','geometry_sha256',
                                                'raw_sha256','text_sha256'))
            and (loc['kind']!='raw_ocr' or loc['text_sha256']==loc['raw_sha256'])
            and loc['passage_id']==_id({k:v for k,v in loc.items() if k!='passage_id'}))


def human_locator(row):
    return f"PDF physical page {row['page']} of {row['page_count']} · {QUALIFIERS[row['kind']]}"
