"""Preserve changed Git data and new main-branch research archives."""
import os, json, re, subprocess, tempfile, hashlib, zipfile
from pathlib import Path
from urllib.request import Request, urlopen

API='https://api.github.com/repos/assafnurbek-sketch/uzpaleoclim'
DEST='UzPac:UzPaC/13_Automatic'
ALLOWED=re.compile(r'(?:uzpac-era5-|uzpac-ghcnd-|era5-|station-audit-|dem-phase|uzpac-dem-)[A-Za-z0-9._-]+')
SCIENTIFIC_ARTIFACTS = {
    'case21-talisman-f11-source-access', 'speleothem-proxy-evidence',
    'chronology-evidence-resolution', 'phase6-chronology-uncertainty',
    'talisman-f11-copra2-reproduction', 'phase1-data-audit',
    'real-data-ml-benchmark', 'phase3-instrumental-calibration',
    'phase7-pseudoproxy-experiments', 'phase4-independent-backtest',
    'case14-16-integrated-scientific-validation', 'case26-uzpac-scientific-report',
    'case8-final-integration',
}
FLAGS=['--retries','4','--retries-sleep','60s','--timeout','120s','--contimeout','120s']

def rc(*args):
    return subprocess.check_output(['rclone',*args,*FLAGS],text=True)

def eligible(a):
    w=a.get('workflow_run') or {}
    return (not a['expired'] and w.get('head_branch')=='main'
            and w.get('head_repository_id')==1490486703
            and (a['name'] in SCIENTIFIC_ARTIFACTS or bool(ALLOWED.fullmatch(a['name']))))

def fingerprint(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1048576), b''): h.update(chunk)
    return h.hexdigest()

def validate(p,a):
    if (p.stat().st_size!=a['size_in_bytes'] or 'sha256:'+fingerprint(p)!=a.get('digest')
            or not zipfile.is_zipfile(p)):
        raise ValueError('Artifact verification failed')

def fetch(a,p):
    aid=int(a['id'])
    if a['size_in_bytes']>4*1024**3: raise ValueError('Artifact exceeds single-file budget')
    token=os.environ['GH_TOKEN']
    if not re.fullmatch('[a-zA-Z0-9_.-]+',token): raise ValueError('Token format')
    subprocess.run(['curl','-q','--config','-','--fail','--silent','--show-error',
        '--proto','=https','--location','--retry','3','--connect-timeout','120',
        '--max-time','1200','-o',str(p),f'{API}/actions/artifacts/{aid}/zip'],
        input=f'header = "Authorization: Bearer {token}"\n',text=True,check=True)
    validate(p,a)

def archive(key,meta,create):
    remote=DEST+'/'+key
    with tempfile.TemporaryDirectory() as td:
        folder=Path(td)
        p=folder/meta['filename']
        create(p)
        meta.update(bytes=p.stat().st_size,sha256=fingerprint(p))
        (folder/'manifest.json').write_text(json.dumps(meta,sort_keys=True))
        rc('copy',td,remote,'--immutable','--checksum')
        rc('check',td,remote,'--download','--one-way')
        marker=folder/'VERIFIED'
        marker.write_text(meta['sha256'])
        rc('copyto',str(marker),remote+'/VERIFIED','--immutable','--checksum')
        print('Verified',key,meta['bytes'],flush=True)

def main():
    rc('mkdir',DEST)
    verified=set(rc('lsf',DEST,'--recursive','--files-only','--include','**/VERIFIED').splitlines())
    tree=subprocess.check_output(['git','rev-parse','HEAD:data'],text=True).strip()
    key='data/'+tree
    if key+'/VERIFIED' not in verified:
        archive(key,{'filename':'data.tar.gz','tree':tree},
            lambda p:subprocess.run(['git','archive','--format=tar.gz','--output='+str(p),tree],check=True))
    errors=[]
    for page in range(1,101):
        req=Request(f'{API}/actions/artifacts?per_page=100&page={page}',
                    headers={'Authorization':'Bearer '+os.environ['GH_TOKEN']})
        with urlopen(req,timeout=120) as resp: rows=json.load(resp)['artifacts']
        for a in rows:
            if not eligible(a):continue
            key='artifacts/'+str(int(a['id']))
            if key+'/VERIFIED' in verified:continue
            try:
                archive(key,{'filename':a['name']+'.zip','id':a['id'],
                             'run':a['workflow_run']['id'],'commit':a['workflow_run']['head_sha']},
                        lambda p:fetch(a,p))
            except (OSError,ValueError,subprocess.CalledProcessError) as error:
                errors.append((a['id'],type(error).__name__))
        if len(rows)<100: break
    else: raise RuntimeError('Pagination limit reached')
    if errors: raise RuntimeError('Incomplete backups: '+str(errors))

if __name__=='__main__':main()
