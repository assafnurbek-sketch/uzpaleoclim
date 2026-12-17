"""Non-destructive immutable snapshots; no credentials in manifests."""
import argparse, hashlib, json, os, re, subprocess, zipfile
from pathlib import Path
from datetime import datetime, timezone

REPO="assafnurbek-sketch/uzpaleoclim"
BASES={
    "main_2026-12-17":"7ed1b35326752a82e754ef68c7f6e64e6140d0a7",
    "pr145_dem_pilot":"f53d15c687ccf8ce9ff2fbb627558e87d48f7a77",
    "pr146_dem_integration":"b61824e02c897391ac4cc9469fbf51f7c19b1be6",
}
def sha256(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    return h.hexdigest()
def valid_artifact(path,record):
    return path.stat().st_size==record["bytes"] and sha256(path)==record["sha256"] and zipfile.is_zipfile(path)
def artifact_filename(record):
    name=record["name"]
    if not re.fullmatch(r"[a-zA-Z0-9._-]+",name) or not isinstance(record["id"],int) or record["id"]<=0:
        raise ValueError("Invalid archive ID/name")
    return f'{record["id"]}-{name}.zip'
def run(args,**kwargs):
    return subprocess.run(args,check=True,**kwargs)

def build(out, inventory, include_artifacts=True):
    out.mkdir(parents=True,exist_ok=False)
    records=[];bad=[]
    targets=dict(BASES)
    current=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()
    if current not in targets.values():targets["current_checkout"]=current
    for label,commit in targets.items():
        dest=out/(label+"-"+commit[:12]+".tar.gz")
        try:
            run(["git","archive","--format=tar.gz","--prefix=uzpaleoclim/",f"--output={dest}",commit])
            records.append({"path":dest.name,"bytes":dest.stat().st_size,"sha256":sha256(dest),"type":"git_tracked_snapshot","commit":commit})
        except (OSError,subprocess.CalledProcessError) as e:
            dest.unlink(missing_ok=True);bad.append({"commit":commit,"type":"git_snapshot","reason":type(e).__name__})
    if include_artifacts:
        token=os.environ.get("GH_TOKEN")
        if not token:raise RuntimeError("Missing GH_TOKEN; no artifact download")
        for record in json.loads(inventory.read_text()):
            name=artifact_filename(record);dest=out/name;part=out/(name+".partial")
            try:
                # Supply the header through curl stdin; never echo credentials.
                if any(c in token for c in '\r\n"\\'):raise ValueError("Invalid token format")
                curl_config=f'header = "Authorization: Bearer {token}"\n'
                run(["curl","--config","-","--fail","--silent","--show-error","--location","--retry","3","--connect-timeout","30","--max-time","300","--output",str(part),f"https://api.github.com/repos/{REPO}/actions/artifacts/{record['id']}/zip"],input=curl_config,text=True)
                if not valid_artifact(part,record):raise ValueError("Artifact SHA or byte count mismatch")
                part.replace(dest)
                records.append({**record,"path":name,"type":"github_actions_artifact_original_zip"})
            except (OSError,ValueError,subprocess.CalledProcessError) as e:
                part.unlink(missing_ok=True);bad.append({"id":record["id"],"type":"artifact","reason":type(e).__name__})
    manifest={"schema":1,"repository":REPO,"created_utc":datetime.now(timezone.utc).isoformat(),"status":"PARTIAL" if bad else "STAGED_LOCAL","files":records,"failed":bad,"limitations":"Archive of selected tracked commits and enumerated artifacts only; not a live Render filesystem or full Git history backup; source ZIPs retained without scientific certification."}
    (out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
    print(f"Staged {len(records)} verified files, {len(bad)} unavailable; manifest written.")
    return not bad

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--inventory",type=Path,default=Path("data/drive_archive/known_artifacts.json"))
    p.add_argument("--skip-artifacts",action="store_true")
    args=p.parse_args()
    # Record partial failures; workflow must still upload verified files and flag incomplete.
    build(args.out,args.inventory,not args.skip_artifacts)
if __name__=="__main__":main()
