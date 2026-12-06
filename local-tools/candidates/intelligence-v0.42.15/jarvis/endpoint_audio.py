"""Exact render-endpoint bridge for the existing owned Windows voice process."""
import hashlib,json,re
from pathlib import Path
from .state import require

PREFIX='wasapi-render:'

def endpoint_id(reference):
    require(isinstance(reference,str) and reference.startswith(PREFIX),'Explicit WASAPI render endpoint required')
    value=reference[len(PREFIX):]
    require(re.fullmatch(r'\{0\.0\.0\.00000000\}\.\{[a-fA-F0-9-]{36}\}',value) is not None,'Invalid render endpoint reference')
    import uuid
    try:uuid.UUID(value[value.rindex('{'):])
    except ValueError:raise ValueError('Invalid render endpoint UUID') from None
    return value

def check_playback(proof,reference):
    endpoint_id(reference)
    require(isinstance(proof,dict) and set(proof)=={'route','endpoint','frames','drained','wav_sha256'} and proof['route']=='wasapi-exact/1','Exact playback evidence required')
    require(proof['endpoint']==reference and type(proof['frames']) is int and 0<proof['frames']<=192000*180 and proof['drained'] is True,'Playback endpoint/frame evidence differs')
    require(isinstance(proof['wav_sha256'],str) and re.fullmatch('[0-9a-f]{64}',proof['wav_sha256']) is not None,'Playback WAV digest required')
    return proof

def play(voice,ticket,folder,reference):
    """No shell interpolation. Exact endpoint and source travel as owned data files."""
    endpoint=endpoint_id(reference);folder=Path(folder)
    wave=folder/'reply.wav';source=Path(__file__).with_suffix('.cs')
    code=source.read_bytes();(folder/'endpoint_audio.cs').write_bytes(code)
    (folder/'endpoint.json').write_text(json.dumps(dict(endpoint=endpoint)),encoding='utf-8')
    wav_hash=hashlib.sha256(wave.read_bytes()).hexdigest()
    script=r"""$ErrorActionPreference='Stop'; [Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); Add-Type -Path (Join-Path (Get-Location) 'endpoint_audio.cs'); $target=Get-Content -LiteralPath (Join-Path (Get-Location) 'endpoint.json') -Raw | ConvertFrom-Json; $result=[JarvisEndpoint.Player]::Play((Join-Path (Get-Location) 'reply.wav'),$target.endpoint); $result | ConvertTo-Json -Compress"""
    result=voice._process(ticket,script,folder,190)
    if result is None:return None
    data=json.loads(result.lstrip('\ufeff'))
    require(set(data)=={'endpoint','frames','drained'} and data['endpoint']==endpoint,'Owned renderer returned another endpoint')
    proof=dict(route='wasapi-exact/1',endpoint=reference,frames=data['frames'],drained=data['drained'],wav_sha256=wav_hash)
    import wave as wav
    with wav.open(str(wave),'rb') as w:require(data['frames']==w.getnframes(),'Owned renderer returned partial frames')
    return check_playback(proof,reference)
