"""Local ComfyUI graph inspection and owner-mediated, conversation-bound model returns."""
import hashlib
import json
from collections import Counter
from pathlib import Path

from .state import require
from .state_paths import VerifiedFile


def read_bytes(path, limit):
    with VerifiedFile(path) as source:
        data = source.stream.read(limit + 1)
        source.check()
    require(len(data) <= limit, 'Input exceeds the size allowed for this operation.')
    return data


def read_json(path, limit):
    data = read_bytes(path, limit)
    obj = json.loads(data.decode('utf-8-sig'))
    require(isinstance(obj, dict), 'Expected a JSON object.')
    return obj, hashlib.sha256(data).hexdigest()


def save_json(path, value):
    with VerifiedFile(path, create=True) as target:
        target.stream.write((json.dumps(value, indent=2, ensure_ascii=False) + '\n').encode('utf-8'))
    return path


def inspect_graph(source, outdir):
    graph, digest = read_json(source, 16 * 1024 * 1024)
    if isinstance(graph.get('nodes'), list):
        nodes = graph['nodes']
        types = [node.get('type') for node in nodes if isinstance(node, dict)]
        form = 'ComfyUI editor workflow'
    else:
        nodes = graph.get('prompt', graph)
        require(isinstance(nodes, dict), 'Expected a ComfyUI prompt dictionary.')
        types = [node.get('class_type') for node in nodes.values() if isinstance(node, dict)]
        form = 'ComfyUI API prompt'
    require(types and len(types) == len(nodes) and all(isinstance(t, str) and t for t in types),
            'The file has no complete ComfyUI node list.')
    report = {'format': form, 'file': Path(source).name, 'source_sha256': digest,
              'nodes': len(types), 'node_types': dict(sorted(Counter(types).items())),
              'runtime_check': 'Offline inspection only. Asset availability and generator suitability are unverified.'}
    path = save_json(outdir / 'workflow-report.json', report)
    return f'{form} with {len(types)} nodes and {len(set(types))} different node types.', [path]


def prepare_handoff(job, outdir, prompt):
    require(0 < len(prompt.strip()) and len(prompt.encode('utf-8')) <= 32000, 'Enter a request of up to 32 KB.')
    request = {'schema': 'jarvis.manual-request/1', 'request_id': job['id'],
               'session': job['session'], 'destination': job['inputs']['destination'], 'prompt': prompt}
    packet = save_json(outdir / 'request.json', request)
    digest = hashlib.sha256(packet.read_bytes()).hexdigest()
    template = {key: request[key] for key in ('request_id', 'session', 'destination')}
    template.update(schema='jarvis.manual-return/1', request_sha256=digest, answer='')
    reply = save_json(outdir / 'return-template.json', template)
    return 'Request and blank return template are ready for manual transfer.', [packet, reply]


def import_handoff(source, original, session, outdir, expected_digest):
    reply, digest = read_json(source, 256 * 1024)
    require(digest == expected_digest, 'Return file changed after selection.')
    require(reply.get('schema') == 'jarvis.manual-return/1', 'Expected a filled manual return template.')
    require(original['state'] == 'complete' and original['capability'] == 'exchange.prepare'
            and original['session'] == session == reply.get('session')
            and original['id'] == reply.get('request_id')
            and original['inputs']['destination'] == reply.get('destination'),
            'The returned file does not match the original request, destination and conversation.')
    packet = next(item for item in original['artifacts'] if item['name'] == 'request.json')
    require(reply.get('request_sha256') == packet['sha256'], 'Request hash mismatch.')
    answer = reply.get('answer')
    require(isinstance(answer, str) and answer.strip(), 'Fill in the answer in the returned file.')
    provenance = {key: reply[key] for key in ('request_id', 'destination', 'session', 'request_sha256')}
    provenance.update(return_sha256=digest, attribution='Imported by the operator. Producer identity unverified.')
    path = outdir / 'answer.txt'
    with VerifiedFile(path, create=True) as target:
        target.stream.write(answer.encode('utf-8'))
    receipt = save_json(outdir / 'return-receipt.json', provenance)
    return 'Reply imported into its original conversation. Attribution is manual.', [path, receipt]
