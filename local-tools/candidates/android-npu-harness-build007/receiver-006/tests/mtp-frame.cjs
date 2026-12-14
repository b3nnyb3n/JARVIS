'use strict';
// Standalone synthetic signed frame used only to exercise the receiving PowerShell helper.
const fs=require('node:fs'),crypto=require('node:crypto');
const {keys,sha}=require('../pc/evidence.cjs'),release=require('../RELEASE.json');
const pair=crypto.generateKeyPairSync('ec',{namedCurve:'prime256v1'});
const pk=pair.publicKey.export({type:'spki',format:'der'});
const body=Buffer.from(JSON.stringify({sample:'SYNTHETIC transport fixture'}));
const empty={publication:'ABSENT',bytes:0,sha256:null};
const records=keys.map(key=>key==='device'?{key,publication:'OBSERVED',bytes:body.length,sha256:sha(body)}:{key,...empty});
const header=Buffer.from(JSON.stringify({format:'JARVIS-NPU-EVIDENCE/3',apk:release.apk,scope:release.scope,snapshot:crypto.randomUUID(),
  phase:'partial',challenge:crypto.randomUUID(),public_key:pk.toString('base64'),device_key_sha256:sha(pk),sequence:'1',time_ms:String(Date.now()),records}));
function field(b){const n=Buffer.alloc(4);n.writeUInt32BE(b.length);return Buffer.concat([n,b]);}
fs.writeFileSync(process.argv[2],Buffer.concat([field(header),field(crypto.sign('sha256',header,pair.privateKey)),body]),{flag:'wx'});
