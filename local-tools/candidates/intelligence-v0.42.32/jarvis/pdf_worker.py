"""Render one admitted PDF page and recognize its printed text using Windows.

The child runs under the desktop account, in a memory-, time-, and process-
limited Job. This is not a filesystem or network security boundary. Its fixed
local worker reads one staged PDF and calls Windows rendering and OCR APIs.
"""
import base64
import binascii
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory
import time
import zlib

from .intake_worker import MEMORY_MIB, _read_regular, _single_process


WORKER_SHA256 = '7711561d06a87be0e71f9e2ad7944a0450e535884ea5c1285f86b8626cc93ca7'
MAX_SOURCE = 64 * 1024 ** 2
MAX_PNG = 24 * 1024 ** 2
MAX_METADATA = 6 * 1024 ** 2
MAX_LOG = 128 * 1024
TIMEOUT_SECONDS = 35
LANGUAGE = re.compile(r'[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8}){0,6}')
HASH = re.compile(r'[0-9a-f]{64}')
FIELDS = frozenset('schema status page page_count width_px height_px source_bytes source_sha256 '
                   'render_sha256 renderer ocr_engine language coordinate_space raw_text lines words '
                   'text_angle confidence windows_build powershell'.split())


def _png_dimensions(png):
    if not 45 <= len(png) <= MAX_PNG or not png.startswith(b'\x89PNG\r\n\x1a\n'):
        raise ValueError('Invalid page PNG.')
    offset = 8
    size = None
    has_image = False
    while offset + 12 <= len(png):
        n, chunk = struct.unpack_from('>I4s', png, offset)
        end = offset + 8 + n
        if end + 4 > len(png) or zlib.crc32(memoryview(png)[offset+4:end]) != struct.unpack_from('>I', png, end)[0]:
            raise ValueError('Incomplete page PNG or chunk checksum mismatch.')
        if offset == 8 and (chunk != b'IHDR' or n != 13):
            raise ValueError('Missing page PNG header.')
        if chunk == b'IHDR':
            if size is not None:
                raise ValueError('Repeated page PNG header.')
            size = struct.unpack_from('>II', png, offset + 8)
        if chunk == b'IDAT':
            has_image = True
        if chunk == b'IEND':
            if n or end + 4 != len(png) or not has_image:
                raise ValueError('Invalid end of page PNG.')
            return size
        offset = end + 4
    raise ValueError('Page PNG is truncated.')


def _integer(value, minimum, maximum):
    return type(value) is int and minimum <= value <= maximum


def _number(value):
    return type(value) in (int, float) and abs(value) <= 1e12 and math.isfinite(value)


def _validate_metadata(data, png, pdf_digest):
    if not isinstance(data, dict) or data.keys() not in (FIELDS, FIELDS | {'host_runtime'}):
        raise ValueError('Unexpected page OCR schema fields.')
    if (data['schema'] != 'jarvis.pdf-page-ocr/1' or data['renderer'] != 'Windows.Data.Pdf.PdfPage.RenderToStreamAsync'
            or data['ocr_engine'] != 'Windows.Media.Ocr.OcrEngine' or data['coordinate_space'] != 'top-left-pixels'
            or data['confidence'] is not None or data['text_angle'] is not None and not _number(data['text_angle'])):
        raise ValueError('Unexpected page OCR method, geometry or confidence.')
    if 'host_runtime' in data:
        if (data['powershell'] is not None or not isinstance(data['host_runtime'], str)
                or not re.fullmatch(r'Microsoft \.NET Framework CLR [0-9.]+', data['host_runtime'])):
            raise ValueError('Unexpected native OCR runtime identity.')
    elif not isinstance(data['powershell'], str) or not re.fullmatch(r'5\.1[.0-9]*', data['powershell']):
        raise ValueError('Missing OCR runtime identity.')
    if (not all(isinstance(data[k], str) for k in ('source_sha256','render_sha256','language','raw_text','windows_build'))
            or not HASH.fullmatch(data['source_sha256']) or pdf_digest is not None and pdf_digest != data['source_sha256']
            or data['render_sha256'] != hashlib.sha256(png).hexdigest()
            or not LANGUAGE.fullmatch(data['language']) or not data['windows_build']):
        raise ValueError('PDF source, rendered page or recognition identity mismatch.')
    if (not _integer(data['source_bytes'], 1, MAX_SOURCE) or not _integer(data['page_count'], 1, 2**31-1)
            or not _integer(data['page'], 1, data['page_count'])):
        raise ValueError('Invalid physical page or original size.')
    w, h = data['width_px'], data['height_px']
    if not _integer(w, 1, 2400) or not _integer(h, 1, 2400) or _png_dimensions(png) != (w, h):
        raise ValueError('OCR geometry does not match the rendered PNG.')
    lines, words = data['lines'], data['words']
    if (not isinstance(lines, list) or len(lines) > 8192 or not isinstance(words, list) or len(words) > 20000
            or data['status'] != ('recognized' if words else 'empty')):
        raise ValueError('Unexpected OCR coverage for the selected page.')
    for index, row in enumerate(lines, 1):
        if (not isinstance(row, dict) or row.keys() != {'line', 'text'} or type(row['line']) is not int
                or row['line'] != index or not isinstance(row['text'], str)):
            raise ValueError('Invalid native OCR line.')
    for row in words:
        if (not isinstance(row, dict) or row.keys() != {'line','text','x','y','width','height'}
                or not _integer(row['line'], 1, len(lines)) or not isinstance(row['text'], str)
                or not all(_number(row[k]) for k in ('x','y','width','height'))):
            raise ValueError('Invalid native OCR word.')
        x, y, width, height = (row[k] for k in ('x','y','width','height'))
        if x < 0 or y < 0 or width <= 0 or height <= 0 or x + width > w or y + height > h:
            raise ValueError('Native OCR returned a rectangle outside the selected page.')


def validate_result(data, pdf_digest=None):
    """Check a retained result and its PNG against optional source SHA-256; return PNG bytes."""
    if not isinstance(data, dict) or data.keys() not in (FIELDS | {'png_base64'}, FIELDS | {'png_base64','host_runtime'}):
        raise ValueError('Unexpected retained page OCR fields.')
    encoded = data['png_base64']
    if not isinstance(encoded, str) or len(encoded) > 4 * ((MAX_PNG + 2) // 3):
        raise ValueError('Retained page PNG exceeds its size limit.')
    metadata = {k:v for k,v in data.items() if k != 'png_base64'}
    try:
        png = base64.b64decode(encoded, validate=True)
        if len(json.dumps(metadata, ensure_ascii=False, separators=(',', ':'), allow_nan=False).encode('utf-8')) > MAX_METADATA:
            raise ValueError('Retained page metadata exceeds its size limit.')
        _validate_metadata(metadata, png, pdf_digest)
    except (binascii.Error, TypeError, UnicodeError, RecursionError) as exc:
        raise ValueError('Invalid retained page encoding.') from exc
    return png


def _system_directory():
    folder = ctypes.create_unicode_buffer(32768)
    length = ctypes.windll.kernel32.GetSystemDirectoryW(folder, len(folder))
    if not 0 < length < len(folder):
        raise OSError('Windows could not identify the system directory.')
    return Path(folder.value)


def _native(work, page, language):
    import _winapi
    from .managed_job import OwnedJob

    system = _system_directory()
    env = dict(SystemRoot=str(system.parent), WINDIR=str(system.parent), TEMP=str(work), TMP=str(work),
               PATH=str(system))
    log = work / 'child.log'
    job = OwnedJob(limit_mib=MEMORY_MIB)
    try:
        _single_process(job)
        deadline = time.monotonic() + TIMEOUT_SECONDS
        job.start(work/'page-reader.exe', [str(page),language], work, env, log)
        while job.alive():
            if time.monotonic() >= deadline:
                raise TimeoutError('The selected PDF page exceeded the 35-second worker time limit.')
            if log.stat().st_size > MAX_LOG:
                raise ValueError('Native worker diagnostics exceeded the size limit.')
            time.sleep(0.05)
        code = _winapi.GetExitCodeProcess(job.process)
    finally:
        if not job.close()['verified']:
            raise ValueError('Could not verify termination of the PDF page worker.')
    if code:
        log_bytes = _read_regular(log, MAX_LOG)
        detail = log_bytes.decode('utf-8', errors='replace').strip().replace(str(work), '[worker]')
        raise ValueError(detail[:700] or 'The native page reader stopped without a result.')


def recognize(original: bytes, page: int, language='en-GB'):
    """Return one selected physical page and its raw OCR. The caller admits the original."""
    if type(original) is not bytes or not 0 < len(original) <= MAX_SOURCE or b'%PDF-' not in original[:1024]:
        raise ValueError('Select a PDF original up to 64 MiB for local recognition.')
    if not _integer(page, 1, 2**31-1) or not isinstance(language, str) or not LANGUAGE.fullmatch(language):
        raise ValueError('Select a positive physical page and an installed recognition language.')
    if os.name != 'nt':
        raise ValueError('Local PDF recognition requires Windows.')
    digest = hashlib.sha256(original).hexdigest()
    try:
        worker = _read_regular(Path(__file__).with_name('pdf_page.exe'), 256 * 1024)
        if hashlib.sha256(worker).hexdigest() != WORKER_SHA256:
            raise ValueError('The installed native PDF worker did not match its verified release.')
        with TemporaryDirectory(prefix='jarvis-pdf-page-') as name:
            work = Path(name)
            for filename, content in [('original.pdf', original), ('page-reader.exe', worker)]:
                with (work / filename).open('xb') as dest:
                    dest.write(content)
            _native(work, page, language)
            data = json.loads(_read_regular(work / 'result.json', MAX_METADATA))
            png = _read_regular(work / 'page.png', MAX_PNG)
            _validate_metadata(data, png, digest)
            if (data['page'] != page or data['source_bytes'] != len(original) or data['language'].casefold() != language.casefold()
                    or hashlib.sha256(_read_regular(work / 'original.pdf', MAX_SOURCE)).hexdigest() != digest):
                raise ValueError('The worker result does not match the admitted original, page and language.')
            data['png_base64'] = base64.b64encode(png).decode('ascii')
            return data
    except (OSError, RuntimeError, ImportError, MemoryError) as exc:
        raise ValueError(str(exc) or 'Native page recognition is unavailable.') from exc
