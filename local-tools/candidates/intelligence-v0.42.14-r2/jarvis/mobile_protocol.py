"""Versioned native command schema and identity value type; no I/O."""
from dataclasses import dataclass
import json, re
from .state import require, GateError

SCHEMA='jarvis.mobile-command/1'
DIRECT_SCHEMA='jarvis.mobile-command/2'
READS={'snapshot','events','outcome','request.inspect'}
FIELDS={
 'snapshot':{'session'}, 'events':{'after'}, 'outcome':{'command_id'},
 'task.create':{'objective','next_action','model'}, 'task.edit':{'task_id','head','changes','reason'},
 'task.decide':{'task_id','head','state','reason'}, 'session.create':{'title'},
 'policy.propose':{'binding','rules','reason'}, 'policy.review':{'binding','rules'},
 'note.create':{'text'}, 'note.review':{'note_id','binding'},
 'context.preview':{'session','model','task_id','note_ids','history_ids'},
 'context.stage':{'preview_binding'}, 'request.prepare':{'stage_id','task_id','task_head'},
 'request.inspect':{'preparation_id'}, 'execution.review':{'preparation_id'},
 'execution.start':{'review_binding'}, 'execution.cancel':{'preparation_id'},
}
CAPS={k:('read' if k in READS else 'synthetic.execute' if k.startswith('execution.') else 'prepare') for k in FIELDS}
DIRECT_FIELDS={
 'delivery.close':{'pending'},
 'conversation.create':{'title'},
 'conversation.preview':{'conversation_id','model','text','task_id','task_head','note_ids','history_ids'},
 'conversation.stage':{'preview_binding'},
 'conversation.prepare':{'stage_id','conversation_id','task_id','task_head'},
 'conversation.page':{'conversation_id','cursor','limit'},
}
READS.add('conversation.page')
CAPS.update({k:'read' if k in READS else 'prepare' for k in DIRECT_FIELDS})


@dataclass(frozen=True)
class Identity:
    principal:str
    device:str
    session:str
    projects:tuple
    capabilities:tuple
    expires:float

    def actor(self):return dict(principal=self.principal,device=self.device,session=self.session)


def decode(wire):
    require(type(wire) is bytes and len(wire)<=32768, 'Command must be bounded UTF-8 bytes')
    def pairs(items):
        d={}
        for k,v in items:
            require(k not in d, 'Duplicate JSON field');d[k]=v
        return d
    d=json.loads(wire.decode('utf-8'),object_pairs_hook=pairs,parse_constant=lambda _:(_ for _ in ()).throw(GateError('Non-finite JSON')))
    require(isinstance(d,dict) and set(d)=={'schema','id','project','operation','expected_revision','arguments'}, 'Unsupported command fields')
    require(d['schema'] in (SCHEMA,DIRECT_SCHEMA),'Unsupported command version')
    fields=FIELDS if d['schema']==SCHEMA else {**{k:v for k,v in FIELDS.items() if not k.startswith('execution.')},**DIRECT_FIELDS}
    require(d['operation'] in fields, 'Unsupported command/version')
    from .resume import ident
    ident(d['id']);ident(d['project'])
    require(isinstance(d['arguments'],dict) and set(d['arguments'])==fields[d['operation']], 'Unsupported operation arguments')
    require(d['expected_revision'] is None or isinstance(d['expected_revision'],str) and re.fullmatch('[0-9a-f]{64}',d['expected_revision']) is not None, 'Invalid revision')
    return d

