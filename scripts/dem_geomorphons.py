"""Optional actual GRASS r.geomorphon path; never substitutes a TPI heuristic."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

def inner(source,output):
    import grass.script as gs
    gs.run_command("r.in.gdal",input=str(source),output="dem",overwrite=True)
    gs.run_command("g.region",raster="dem")
    gs.run_command("r.geomorphon",elevation="dem",forms="forms",search=300,flat=1,flags="m",overwrite=True)
    gs.run_command("r.out.gdal",input="forms",output=str(output),format="GTiff",type="Byte",nodata=255,overwrite=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--window",required=True,type=Path);p.add_argument("--out",required=True,type=Path);p.add_argument("--inside-grass",action="store_true")
    a=p.parse_args()
    if a.inside_grass:
        inner(a.window.resolve(),a.out.resolve());return
    if not shutil.which("grass"):raise SystemExit("GRASS unavailable: no geomorphon result generated")
    from osgeo import gdal
    from dem_acquire import digest
    raw=gdal.Open(str(a.window))
    if raw is None or not raw.GetSpatialRef().IsProjected():raise ValueError("Metric projected raster required")
    with tempfile.TemporaryDirectory() as tmp:
        target=Path(tmp)/"forms.tif"
        subprocess.run(["grass","--tmp-location",str(a.window.resolve()),"--exec","python3",str(Path(__file__).resolve()),
                        "--window",str(a.window.resolve()),"--out",str(target),"--inside-grass"],check=True,timeout=600)
        ds=gdal.Open(str(target))
        if ds is None or ds.RasterXSize!=raw.RasterXSize or ds.RasterYSize!=raw.RasterYSize:raise ValueError("Unexpected output grid")
        val=int(ds.ReadAsArray()[ds.RasterYSize//2,ds.RasterXSize//2])
        if not 1<=val<=10:raise ValueError("Missing or invalid central geomorphon class")
        ds=None
        a.out.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(target,a.out)
        a.out.with_suffix(".json").write_text(json.dumps({"method":"GRASS r.geomorphon","search_m":300,"flat_deg":1,
            "central_class_code":val,"input_sha256":digest(a.window),"output_sha256":digest(a.out),"status":"EXPLORATORY_MODERN_DSM"},indent=2))
if __name__=="__main__":main()
