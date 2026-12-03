#!/usr/bin/env python3
"""One-off, offline integrity audit for Vibress rehearsal artifact 15765517793.
No approval is inferred; no candidate code is executed.
"""
import argparse
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tarfile
import tempfile
import zipfile

REV = 'f674de8cfefa869864f289bd7b9ccc0705ec0bcb'
VERSION = '1.2.0'
OUTER = 'd0ad027cf169dce224fa1dc0975b4844998c648310c532f61bb799d6ff0f4b55'
KEY = 'bcadb3907205d8d3f7c781aee27e25ec03984baf78c432de86846b06a2dee4c1'
DESC = 'vibress-release-descriptor.json'
DIST = 'vibress-dist-v1.2.0.tar.gz'
CLI = 'vibress-cli-v1.2.0.zip'
PUB = 'candidate-rehearsal-cosign.pub'
PLAN = 'promotion/promotion-plan.json'
EVIDENCE = 'promotion/supply-chain-evidence.json'
PINS = {
    DESC: 'e89b7c330760017b46e2fa45d330b526a5680720de5e26467d101206befa8137',
    DESC+'.sig': 'd2495f27cbf9b9c5d74c4168009cb26eebf82e2557f64fe589044b1b10080bda',
    DIST: 'fd3415ee49865fcee64705a7c467e651eab75f1f54ecccde41f2ee58c1847401',
    'SHA256SUMS': 'e45e678c4e671b3016895046465b56646f1c3dda1a6b47a30ba25f4a22a16c82',
    CLI: 'e078dbe09b9dd4568fee588dcd977e1106c6a0edb7d36001e6108503b1dc194a',
    CLI+'.sig': 'c2bcf3403c4d6d7df3124534aa9f1da6a4d512c0b1c2097e5b447440a385ac0a',
    CLI+'.sha256': '12b0337b72fd86f92928034bd8a9567dba8304eb6532478c03cab7ef134d3035',
    PUB: '0ceb1364eb3e25f2abff1d2f7d935e8a08d41a9b482473642b82d417f50ec2de',
    PLAN: 'bf879c5d6bab4ec24feae6563690ac3c27c1559a20ce71cc0f61df90371d9203',
    EVIDENCE: '31b61ddfb9e8709b34aba90985bba5f383c02f1c13e1cb81e0b80a78f3f97677',
}
BLOBS = {
    'compose.dist.yml': '432ccb459a5d51d7092ebe09ec019c342b267e79',
    'infrastructure/env.prod.example': '9f67e0d134ee24df042949abc583ae19ab52ed57',
    'scripts/install.sh': 'c6681fd0a9666a190d8402b6c8ce038ad3f6f795',
    'scripts/backup.sh': 'b9d84b410cea9908eb51be78cdf1707d9657831c',
    'scripts/restore.sh': '68582c5c7c288e6ef01c0b901d160f04ef3da229',
    'scripts/backup-database.sh': '53f92b9e0b2580027d0565404f904c2ae586f3d1',
    'scripts/restore-database.sh': '60db197804436928fad6dad74ab96a472494b519',
}
COMPONENTS = {'api','worker','web','admin','portal','gateway'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read_regular(path, max_bytes):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as f:
        require(stat.S_ISREG(os.fstat(f.fileno()).st_mode), 'Expected regular input file')
        data = f.read(max_bytes+1)
    require(0 < len(data) <= max_bytes, 'Input size out of bounds')
    return data


def load_zip(data, names):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        infos = z.infolist()
        require(len(infos) == len(names) and {x.filename for x in infos} == names, 'ZIP inventory mismatch')
        require(all(x.orig_filename == x.filename and not x.is_dir() and not (x.flag_bits & 1)
                    and x.file_size <= 2*1024*1024 and (not (x.external_attr >> 16) or
                    stat.S_IFMT(x.external_attr >> 16) in (0, stat.S_IFREG)) for x in infos), 'Unsafe ZIP member')
        return {x.filename: z.read(x) for x in infos}


def signature(pub, data, sig):
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        (p/'key').write_bytes(pub)
        der = subprocess.check_output(['openssl','pkey','-pubin','-in',str(p/'key'),'-outform','DER'], timeout=10)
        require(sha(der)==KEY, 'Test key fingerprint mismatch')
        (p/'data').write_bytes(data)
        (p/'sig').write_bytes(base64.b64decode(sig.strip(), validate=True))
        result = subprocess.run(['openssl','dgst','-sha256','-verify',str(p/'key'),'-signature',str(p/'sig'),str(p/'data')],
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=10)
        require(result.returncode==0, 'Signature verification failed')


def audit(path):
    outer = read_regular(path, 1024*1024)
    require(len(outer)==34723 and sha(outer)==OUTER, 'Outer artifact identity mismatch')
    files = load_zip(outer,set(PINS))
    for n,pin in PINS.items():
        require(sha(files[n])==pin, 'Inner digest mismatch: '+n)
    for name in (DESC,CLI):
        signature(files[PUB],files[name],files[name+'.sig'])
    require(files['SHA256SUMS']==f'{PINS[DIST]}  {DIST}\n{PINS[DESC]}  {DESC}\n'.encode(), 'Invalid checksum list')
    require(files[CLI+'.sha256']==f'{PINS[CLI]}  {CLI}\n'.encode(), 'Invalid CLI checksum')
    desc = json.loads(files[DESC]); plan=json.loads(files[PLAN]); evidence=json.loads(files[EVIDENCE])
    require(desc['schemaVersion']==1 and desc['repository']=='vibress/vibress' and desc['revision']==REV and desc['version']==VERSION and desc['tag']=='v'+VERSION and desc['cliArchive']==CLI and desc['composeFile']=='compose.dist.yml', 'Descriptor identity mismatch')
    for field,name in [('distBundleSha256',DIST),('cliArchiveSha256',CLI),('promotionPlanSha256',PLAN),('supplyChainEvidenceSha256',EVIDENCE)]:
        require(desc[field]=='sha256:'+PINS[name], 'Descriptor binding mismatch: '+field)
    tarfiles={}
    with tarfile.open(fileobj=io.BytesIO(files[DIST]),mode='r:gz') as t:
        seen=set()
        for m in t:
            name=m.name.removeprefix('./')
            require(name not in seen and not m.pax_headers, 'Duplicate or extended tar entry'); seen.add(name)
            if m.isdir():
                require(name in {'.','scripts','infrastructure'}, 'Unexpected directory'); continue
            require(name in BLOBS and m.isfile() and not m.issparse() and 0<m.size<=2*1024*1024 and not m.mode & 0o7000, 'Unexpected tar file')
            b=t.extractfile(m).read()
            require(hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()==BLOBS[name], 'Git blob mismatch: '+name)
            tarfiles[name]=b
    require(set(tarfiles)==set(BLOBS), 'Tar inventory mismatch')
    require(desc['composeSha256']=='sha256:'+sha(tarfiles['compose.dist.yml']), 'Compose binding mismatch')
    require(set(desc['images'])==COMPONENTS and len(plan['images'])==6 and {i['component']:i['index'] for i in plan['images']}==desc['images'], 'OCI index mismatch')
    for d in (plan,evidence):
        require(d['revision']==REV and d['version']==VERSION and str(d['runId'])=='47185684495' and str(d['attempt'])=='1','Plan/evidence identity mismatch')
    manifests={}
    for i in plan['images']:
        require(i['proposedRepository']=='ghcr.io/vibress/'+i['component'] and len(i['manifests'])==2,'Invalid OCI plan')
        require({m['platform']['architecture'] for m in i['manifests']}=={'amd64','arm64'},'Missing architecture')
        for m in i['manifests']:
            require(m['platform']['os']=='linux' and re.fullmatch(r'sha256:[0-9a-f]{64}',m['digest']),'Invalid manifest identity')
            manifests[(i['component'],'linux/'+m['platform']['architecture'])]=m['digest']
    require(len(evidence['platformEvidence'])==12 and {(e['component'],e['platform']):e['manifest'] for e in evidence['platformEvidence']}==manifests,'Evidence binding mismatch')
    cli_names={'LICENSE','package.json','manifest.json',*('dist/'+x+'.js' for x in ('cli','doctor','i18n','lock'))}
    cli=load_zip(files[CLI],cli_names)
    with zipfile.ZipFile(io.BytesIO(files[CLI])) as z:
        require(all(x.compress_type==zipfile.ZIP_STORED and x.create_system==3 and stat.S_ISREG(x.external_attr>>16) for x in z.infolist()),'Invalid CLI ZIP metadata')
    manifest=json.loads(cli.pop('manifest.json'))
    require(manifest=={'schemaVersion':1,'repository':'vibress/vibress','version':VERSION,'revision':REV,'entrypoint':'dist/cli.js','files':{n:sha(b) for n,b in cli.items()}}, 'CLI manifest mismatch')
    return files,tarfiles


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('artifact',type=Path); p.add_argument('--stage-parent',type=Path,help='Optional private existing parent; stage only the verified bytes, not executable')
    a=p.parse_args(); files,tarfiles=audit(a.artifact)
    report={'artifactId':15765517793,'revision':REV,'artifactSha256':OUTER,'testKeyFingerprint':KEY,'innerFiles':len(files),'gitBlobs':len(tarfiles),'signaturesVerifiedWithOpenSSL':2,'ociIndexBindings':6,'nativeManifestBindings':12,'executedCandidate':False,'productionApproved':False,'acceptance':'NOT_RUN'}
    if a.stage_parent:
        parent=a.stage_parent; info=parent.lstat()
        require(parent.is_absolute() and stat.S_ISDIR(info.st_mode) and info.st_uid==os.geteuid() and not info.st_mode&0o077, 'Expected private absolute stage parent')
        root=Path(tempfile.mkdtemp(prefix='candidate-',dir=parent))
        for n,b in {**files,'bootstrap-install.sh':tarfiles['scripts/install.sh']}.items():
            f=root/n; f.parent.mkdir(parents=True,exist_ok=True); f.write_bytes(b); f.chmod(0o600)
        report['stage']=str(root)
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()
