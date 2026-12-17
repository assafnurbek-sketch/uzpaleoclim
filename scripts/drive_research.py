"""Reacquire pinned public sources, never replace a source that changed."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib, json, os, re, shutil, subprocess, sys
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / 'data/drive_research'
REMOTE = 'UzPac:UzPaC'
TARGET = REMOTE + '/12_Research/2026-12-17'
STATION = '11_Version_Archives/github-actions/50119047159-1/files/17093415919-station-audit-1.zip'
HOSTS = {'copernicus-dem-30m.s3.amazonaws.com','copernicus-dem-90m.s3.amazonaws.com',
         'data.hydrosheds.org','noaa-ghcn-pds.s3.amazonaws.com'}
FLAGS = ['--retries','3','--contimeout','120s','--timeout','120s']

def digest(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def validate(r):
    for key in ('path','git'):
        if key in r and (not re.fullmatch(r'[a-zA-Z0-9_./-]+',r[key]) or
                         any(x in ('.','..','') for x in r[key].split('/'))):
            raise ValueError('Unsafe path')
    if 'git' in r and not r['git'].startswith('data/'):
        raise ValueError('Invalid data path')
    if sum(k in r for k in ('git','archive','metadata','url')) != 1:
        raise ValueError('Expected exactly one origin')
    if 'url' in r:
        u=urlsplit(r['url'])
        if u.scheme!='https' or u.netloc not in HOSTS: raise ValueError('Unexpected host')
    if 'archive' in r and r['archive']!=STATION: raise ValueError('Unexpected archive')
    if not re.fullmatch('[a-f0-9]{64}',r['sha256']) or r['bytes']<=0: raise ValueError('Bad fingerprint')

def require_match(p,r):
    if p.stat().st_size != r['bytes'] or digest(p)!=r['sha256']:
        raise ValueError('Source bytes changed')

def sources():
    rows=json.loads((INDEX/'sources.json').read_text())
    for r in rows: validate(r)
    if len(rows)!=338 or len({r['path'] for r in rows})!=338 or sum(r['bytes'] for r in rows)!=3383144240:
        raise ValueError('Inventory mismatch')
    return rows

def stage(work):
    rows=sources()
    tiles=json.loads((INDEX/'tiles.json').read_text())
    files=work/'files'
    files.mkdir(parents=True,exist_ok=False)
    def prepare(r):
        target=files/r['path']
        target.parent.mkdir(parents=True,exist_ok=True)
        part=work/(hashlib.sha256(r['path'].encode()).hexdigest()+'.part')
        try:
            if 'url' in r:
                subprocess.run(['curl','-q','--fail','--silent','--show-error','--proto','=https',
                    '--location','--max-redirs','3','--retry','3','--retry-all-errors',
                    '--connect-timeout','120','--speed-time','120','--speed-limit','1',
                    '--max-time','600','--max-filesize',str(r['bytes']),'-o',str(part),r['url']],check=True)
            elif 'metadata' in r: part.write_text(json.dumps(tiles[r['metadata']],indent=2))
            elif 'git' in r:
                src=(ROOT/r['git']).resolve()
                if not src.is_relative_to(ROOT/'data'): raise ValueError('Outside source root')
                shutil.copyfile(src,part)
            else: shutil.copyfile(work/'station.zip',part)
            require_match(part,r)
            part.replace(target)
            return None
        except (ValueError,KeyError,OSError,subprocess.CalledProcessError) as e:
            return {'path':r['path'],'error':type(e).__name__}
        finally: part.unlink(missing_ok=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        missing=[x for x in pool.map(prepare,rows) if x]
    good=[r for r in rows if (files/r['path']).is_file()]
    report={'files':good,'unavailable':missing,'bytes':sum(x['bytes'] for x in good),
            'commit':os.getenv('GITHUB_SHA'),'run':os.getenv('GITHUB_RUN_ID')}
    (work/'inventory.json').write_text(json.dumps(report,indent=2))
    print('Staged',len(good),'bytes',report['bytes'],'unavailable',len(missing),flush=True)
    for m in missing: print(m)

def copy(work):
    report=json.loads((work/'inventory.json').read_text())
    if not report['files']: raise RuntimeError('No verified input')
    def rc(*args):
        subprocess.run(['rclone',*args,*FLAGS],check=True)
    rc('copy',str(work/'files'),TARGET+'/files','--immutable','--checksum','--transfers','4')
    rc('check',str(work/'files'),TARGET+'/files','--download','--one-way','--checkers','4')
    print('Remote byte check passed:',len(report['files']),report['bytes'],flush=True)
    if report['unavailable']: raise RuntimeError('Partial inventory. Review unavailable list.')
    rc('copyto',str(work/'inventory.json'),TARGET+'/manifests/'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']+'.json','--immutable','--checksum')

if __name__=='__main__':
    {'stage':stage,'copy':copy}[sys.argv[1]](Path(sys.argv[2]))
