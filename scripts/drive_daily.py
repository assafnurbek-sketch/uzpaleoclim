"""Preserve changed Git data and new main-branch research archives."""
import argparse, os, json, re, subprocess, tempfile, hashlib, zipfile, shutil
from repository_data_store import classification, archived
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
    'oasis-source-radar-candidates', 'case12-13-proxy-chronology-formula-audit',
    'case17-19-evidence-and-scientific-closure', 'talisman-f11-copra2-reproduction-manual',
    'uzpac-case2-integrated-validation',
}
# Explicitly reviewed acquisition runs; a retry keeps the original run ID.
APPROVED_RECOVERY = {
    50000894980: ('data/era5-recovery-150', '3851704aa450f3b00f9389e98a1e7c8d2064d0f6', 'era5-150'),
    50013521313: ('data/era5-recovery-next50', '2525ed45a993af953538998310b466dcd1e6fa37', 'era5-next50'),
}
REPO_ID = 1490486703
FLAGS=['--retries','4','--retries-sleep','60s','--timeout','120s','--contimeout','120s']

def rc(*args):
    return subprocess.check_output(['rclone',*args,*FLAGS],text=True)

def eligible(a):
    w=a.get('workflow_run') or {}
    if a.get('expired', True) or w.get('head_repository_id') != REPO_ID:
        return False
    name = a.get('name', '')
    if w.get('head_branch') == 'main':
        return name in SCIENTIFIC_ARTIFACTS or bool(ALLOWED.fullmatch(name))
    approved = APPROVED_RECOVERY.get(w.get('id'))
    if not approved or w.get('repository_id') != REPO_ID:
        return False
    branch, sha, prefix = approved
    return (w.get('head_branch') == branch and w.get('head_sha') == sha
            and bool(re.fullmatch(rf'{prefix}-{w["id"]}-[1-9][0-9]*', name)))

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

def additional_research(index):
    """Fingerprint tracked research outside data/ (covered by the data tree).
    Stable across code-only changes; same classification as the verified #149 archive.
    """
    rows = []
    for entry in index.split(b'\0'):
        if not entry:
            continue
        header, path = entry.decode('utf-8').split('\t', 1)
        mode, sha, stage = header.split()
        if stage != '0':
            raise ValueError('Unmerged index')
        if not path.startswith('data/') and archived({'kind': classification(path)}):
            if mode not in ('100644', '100755'):
                raise ValueError('Unsupported research object')
            rows.append((path, mode, sha))
    rows.sort()
    key = hashlib.sha256(json.dumps(rows, separators=(',', ':')).encode()).hexdigest()
    return key, rows

def archive_research(verified):
    index = subprocess.check_output(['git', 'ls-files', '-z', '--stage'])
    finger, rows = additional_research(index)
    key = 'research/'+finger
    if rows and key+'/VERIFIED' not in verified:
        def make_zip(p):
            with zipfile.ZipFile(p, 'w', compression=zipfile.ZIP_DEFLATED) as z:
                for path, mode, sha in rows:
                    info = zipfile.ZipInfo(path)
                    info.compress_type = zipfile.ZIP_DEFLATED
                    info.external_attr = int(mode, 8) << 16
                    # Git blobs (not mutable working files); deterministic ZIP metadata.
                    with subprocess.Popen(['git','cat-file','blob',sha],stdout=subprocess.PIPE) as proc:
                        with z.open(info,'w',force_zip64=True) as dst:
                            shutil.copyfileobj(proc.stdout,dst,1048576)
                        if proc.wait():
                            raise RuntimeError('Cannot read tracked research blob')
        archive(key, {'filename':'research.zip','fingerprint':finger,
                      'files':[{'path':p,'mode':m,'git_sha':h} for p,m,h in rows]}, make_zip)

def main(run_id=None):
    if run_id is not None and run_id not in APPROVED_RECOVERY:
        raise ValueError('Unapproved recovery run')
    rc('mkdir',DEST)
    verified=set(rc('lsf',DEST,'--recursive','--files-only','--include','**/VERIFIED').splitlines())
    if run_id is None:
        tree=subprocess.check_output(['git','rev-parse','HEAD:data'],text=True).strip()
        key='data/'+tree
        if key+'/VERIFIED' not in verified:
            archive(key,{'filename':'data.tar.gz','tree':tree},
                lambda p:subprocess.run(['git','archive','--format=tar.gz','--output='+str(p),tree],check=True))
        archive_research(verified)
    errors=[]
    eligible_count = saved = skipped = 0
    endpoint = f'{API}/actions/artifacts' if run_id is None else f'{API}/actions/runs/{run_id}/artifacts'
    for page in range(1,101):
        req=Request(f'{endpoint}?per_page=100&page={page}',
                    headers={'Authorization':'Bearer '+os.environ['GH_TOKEN']})
        with urlopen(req,timeout=120) as resp: rows=json.load(resp)['artifacts']
        for a in rows:
            if not eligible(a):continue
            if run_id is not None and (a.get('workflow_run') or {}).get('id') != run_id:
                continue
            eligible_count += 1
            key='artifacts/'+str(int(a['id']))
            if key+'/VERIFIED' in verified:
                skipped += 1
                continue
            try:
                archive(key,{'filename':a['name']+'.zip','id':a['id'],
                             'run':a['workflow_run']['id'],'commit':a['workflow_run']['head_sha']},
                        lambda p:fetch(a,p))
                saved += 1
            except (OSError,ValueError,subprocess.CalledProcessError) as error:
                errors.append((a['id'],type(error).__name__))
        if len(rows)<100: break
    else: raise RuntimeError('Pagination limit reached')
    print(f'Archive summary: eligible={eligible_count} saved={saved} already_verified={skipped} errors={len(errors)}',flush=True)
    if errors: raise RuntimeError('Incomplete backups: '+str(errors))
    if run_id is not None and eligible_count == 0:
        raise RuntimeError('No eligible recovery artifacts; consult acquisition status')

if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id',type=int)
    main(parser.parse_args().run_id)
