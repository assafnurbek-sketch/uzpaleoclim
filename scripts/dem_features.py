"""Exploratory terrain and hydrology on a bounded, metric DEM window.

Original elevations are never conditioned in place. Local catchment metrics are
NOT basin-wide estimates; edge contributions are unknown. No climate predictions.
"""
import argparse
import heapq
import json
import math
from pathlib import Path
import numpy as np
from scipy import ndimage

D8=((-1,0),(-1,1),(0,1),(1,1),(1,0),(1,-1),(0,-1),(-1,-1))
def topography(z,d,radius_m=300):
    if z.ndim!=2 or min(z.shape)<3 or not np.isfinite(d) or d<=0:raise ValueError("Invalid metric grid")
    valid=np.isfinite(z)
    interior=ndimage.minimum_filter(valid.astype(np.uint8),size=3,mode="constant")==1
    # Row axis points south, column east. Central finite differences.
    south,east=np.gradient(z,d,d)
    grade=np.hypot(south,east)
    slope=np.degrees(np.arctan(grade))
    aspect=np.mod(np.degrees(np.arctan2(-east,south)),360)
    aspect[grade<1e-10]=np.nan
    curvature=(np.gradient(east,d,axis=1)+np.gradient(south,d,axis=0))
    curvature_valid=ndimage.minimum_filter(valid.astype(np.uint8),size=5,mode="constant")==1
    # Riley TRI = sqrt(sum of squared differences from center). Roughness = 3x3 range.
    ss=np.zeros_like(z,dtype=float)
    for dy,dx in D8:ss+=(np.roll(np.roll(z,dy,0),dx,1)-z)**2
    tri=np.sqrt(ss)
    rough=ndimage.maximum_filter(np.where(valid,z,-np.inf),3)-ndimage.minimum_filter(np.where(valid,z,np.inf),3)
    r=max(1,int(radius_m/d))
    yy,xx=np.ogrid[-r:r+1,-r:r+1]
    disk=((yy**2+xx**2)*d*d<=radius_m**2).astype(float);disk[r,r]=0
    if not disk.any():raise ValueError("TPI radius too small")
    n=ndimage.convolve(valid.astype(float),disk,mode="constant")
    sums=ndimage.convolve(np.where(valid,z,0),disk,mode="constant")
    tpi=np.where(valid&(n==disk.sum()),z-sums/np.maximum(n,1),np.nan)
    disk[r,r]=1
    rr=ndimage.maximum_filter(np.where(valid,z,-np.inf),footprint=disk,mode="constant",cval=-np.inf)-ndimage.minimum_filter(np.where(valid,z,np.inf),footprint=disk,mode="constant",cval=np.inf)
    full=ndimage.convolve(valid.astype(float),disk,mode="constant")==disk.sum()
    rr[~full]=np.nan
    curvature[~curvature_valid]=np.nan
    for arr in (slope,aspect,tri,rough,grade):arr[~interior]=np.nan
    return {"slope_deg":slope,"aspect_deg":aspect,"laplacian_curvature_m_inv":curvature,"riley_tri_m":tri,"roughness_m":rough,"tpi_m":tpi,"relative_relief_m":rr,"grade":grade}

def hydrology(z,d,stream_area_m2=100_000):
    """Priority-flood + steepest D8, flat routing by flood visitation rank.

    Raster boundary cells are outlets; all downstream of a boundary cell flagged
    as possibly externally influenced. Full-basin inflow not estimated.
    """
    if z.ndim!=2 or min(z.shape)<3 or not np.isfinite(z).all() or d<=0 or stream_area_m2<=0:raise ValueError("Hydrology requires a complete metric window")
    h,w=z.shape;n=h*w
    orig=z.ravel();filled=orig.copy();rank=np.full(n,-1,dtype=np.int64)
    par=np.full(n,-1,dtype=np.int64);seen=np.zeros(n,bool);heap=[]
    edge=np.zeros((h,w),bool);edge[[0,-1],:]=True;edge[:,[0,-1]]=True
    for i in np.flatnonzero(edge.ravel()):seen[i]=True;heapq.heappush(heap,(filled[i],int(i)))
    order=[]
    while heap:
        val,i=heapq.heappop(heap);rank[i]=len(order);order.append(i)
        y,x=divmod(i,w)
        for dy,dx in D8:
            yy,xx=y+dy,x+dx
            if 0<=yy<h and 0<=xx<w:
                j=yy*w+xx
                if not seen[j]:
                    seen[j]=True;filled[j]=max(orig[j],val);par[j]=i
                    heapq.heappush(heap,(filled[j],j))
    rec=np.full(n,-1,dtype=np.int64);direction=np.full(n,-1,dtype=np.int8);length=np.zeros(n)
    for i in order:
        if edge.ravel()[i]:continue
        y,x=divmod(i,w);best=-1;score=0;bestdir=-1
        for k,(dy,dx) in enumerate(D8):
            yy,xx=y+dy,x+dx
            if 0<=yy<h and 0<=xx<w:
                j=yy*w+xx
                grad=(filled[i]-filled[j])/(d*math.hypot(dy,dx))
                if grad>score and rank[j]<rank[i]:best=j;score=grad;bestdir=k
        if best<0:
            best=par[i]
            yy,xx=divmod(best,w);bestdir=D8.index((yy-y,xx-x))
        rec[i]=best;direction[i]=bestdir
        length[i]=d*math.hypot(*D8[bestdir])
        if not rank[best]<rank[i]:raise RuntimeError("Flow cycle")
    area=np.full(n,d*d);edge_influence=edge.ravel().copy()
    # Cells adjacent to clipped boundary could receive outside inflow even though
    # boundary is treated as outlet. Propagate all 1-pixel inner ring flags too.
    edge_influence|=ndimage.maximum_filter(edge.astype(np.uint8),size=3).ravel().astype(bool)
    for i in reversed(order):
        j=rec[i]
        if j>=0:area[j]+=area[i];edge_influence[j]|=edge_influence[i]
    stream=area>=stream_area_m2
    outlet=np.full(n,-1,dtype=np.int64);hand=np.full(n,np.nan);drain=np.full(n,-1,dtype=np.int64)
    for i in order:
        j=rec[i]
        outlet[i]=i if j<0 else outlet[j]
        drain[i]=i if stream[i] else drain[j] if j>=0 else -1
        if drain[i]>=0:
            # Raw-surface HAND; negative differences indicate altered flow paths
            # and are NOT clipped to zero.
            hand[i]=orig[i]-orig[drain[i]]
    dist=ndimage.distance_transform_edt(~stream.reshape(h,w),sampling=(d,d)) if stream.any() else np.full((h,w),np.nan)
    grade=topography(z,d)["grade"]
    specific=area.reshape(h,w)/d
    with np.errstate(divide="ignore",invalid="ignore"):
        twi=np.where(grade>0,np.log(specific/grade),np.nan)
        spi=np.where(grade>0,specific*grade,np.nan)
    # Lower-bound drainage density measured by routed stream link lengths.
    density=float(length[stream].sum()/(n*d*d)*1000) # km/km²
    return {"flow_dir_d8":direction.reshape(h,w),"upstream_area_m2":area.reshape(h,w),
        "local_outlet_id":outlet.reshape(h,w),"possible_edge_inflow":edge_influence.reshape(h,w),
        "twi":twi,"spi_m":spi,"hand_raw_m":hand.reshape(h,w),"channel_mask":stream.reshape(h,w),
        "modeled_channel_distance_m":dist,"depression_fill_depth_m":(filled-orig).reshape(h,w),
        "drainage_density_km_per_km2":density,"stream_threshold_m2":stream_area_m2,
        "local_outlet_count":int(len(np.unique(outlet)))}

def horizons(z,d,center,range_m=2500,sectors=24):
    """Directional maximum angle along nearest-cell rays; grid north not true north."""
    y,x=center;angles=np.arange(sectors)*360/sectors
    dist=np.arange(d,range_m+d/100,d)
    if not len(dist) or not np.isfinite(z[y,x]):raise ValueError("Invalid horizon center")
    vals=[]
    for a in np.radians(angles):
        dy=np.rint(-np.cos(a)*dist/d).astype(int);dx=np.rint(np.sin(a)*dist/d).astype(int)
        yy=y+dy;xx=x+dx
        if not ((yy>=0)&(yy<z.shape[0])&(xx>=0)&(xx<z.shape[1])).all():raise ValueError("Horizon outside DEM")
        zz=z[yy,xx]
        if not np.isfinite(zz).all():raise ValueError("Incomplete horizon ray")
        hr=np.hypot(dy,dx)*d
        vals.append(float(np.degrees(np.max(np.arctan2(zz-z[y,x],hr)))))
    return angles,np.array(vals)

def solar(lat_deg,decl_deg,az_deg,horizon_deg,slope_deg,aspect_deg,grid_north_true_deg,step_minutes=10):
    """Representative clear-geometry extraterrestrial direct energy, not actual irradiance."""
    phi,delta=np.radians([lat_deg,decl_deg])
    beta=np.radians(slope_deg);asp=np.radians(aspect_deg if np.isfinite(aspect_deg) else 0)
    ts=np.arange(-720+step_minutes/2,720,step_minutes)
    H=np.radians(ts/4)
    east=-np.cos(delta)*np.sin(H)
    north=np.cos(phi)*np.sin(delta)-np.sin(phi)*np.cos(delta)*np.cos(H)
    up=np.sin(phi)*np.sin(delta)+np.cos(phi)*np.cos(delta)*np.cos(H)
    az=np.mod(np.degrees(np.arctan2(east,north))-grid_north_true_deg,360)
    alt=np.degrees(np.arcsin(np.clip(up,-1,1)))
    hz=np.interp(az,az_deg,horizon_deg,period=360)
    sun=(alt>0)&(alt>hz)
    azr=np.radians(az)
    incidence=np.sin(beta)*np.cos(asp-azr)*np.sqrt(np.maximum(0,1-up*up))+np.cos(beta)*up
    energy=np.sum(np.where(sun,np.maximum(0,incidence),0))*1361*step_minutes*60/1e6
    return {"potential_direct_MJ_m2_day":float(energy),"potential_visible_sun_hours":float(sun.sum()*step_minutes/60),
            "terrain_shadow_hours":float(((alt>0)&~sun).sum()*step_minutes/60)}

def point_metrics(z,d,lat,center,grid_north_true_deg):
    t=topography(z,d);h=hydrology(z,d);y,x=center
    az,hor=horizons(z,d,center)
    def val(a):
        if isinstance(a,np.ndarray):
            v=a[y,x].item();return v if isinstance(v,bool) or np.isfinite(v) else None
        return a
    result={k:val(v) for k,v in t.items() if k!="grade"}
    result.update({k:val(v) for k,v in h.items()})
    result["elevation_m"]=float(z[y,x])
    result["hypsometry_window"]={k:float(v) for k,v in zip(["min","p10","median","p90","max"],np.percentile(z,[0,10,50,90,100]))}
    result["horizon_grid_azimuth_deg"]=az.tolist();result["horizon_angle_deg"]=hor.tolist()
    result["sky_view_horizontal_approx"]=float(np.mean(np.cos(np.radians(np.maximum(0,hor)))**2))
    result["wind_shelter_directional_angle_deg"]=np.maximum(0,hor).tolist()
    result["wind_exposure_directional_angular_open_fraction"]=(1-np.maximum(0,hor)/90).tolist()
    result["terrain_barrier_max_angle_deg"]=float(hor.max())
    result["cold_air_pooling_screen"]={"negative_tpi_m":max(0,-result["tpi_m"]) if result["tpi_m"] is not None else None,"local_fill_depth_m":result["depression_fill_depth_m"],"not_temperature":True}
    result["orographic_exposure_screen"]={"directional_horizon_angles_deg":hor.tolist(),"requires_wind_and_moisture":True}
    result["floodplain_screen"]={"hand_raw_m":result["hand_raw_m"],"slope_deg":result["slope_deg"],"not_flood_risk":True}
    result["solar_geometry"]={season:solar(lat,decl,az,hor,result["slope_deg"],result["aspect_deg"] if result["aspect_deg"] is not None else np.nan,grid_north_true_deg)
                              for season,decl in [("winter_solstice",-23.44),("equinox",0),("summer_solstice",23.44)]}
    result["geomorphons"]=None
    result["geomorphons_status"]="PENDING_GRASS_R_GEOMORPHON_NOT_APPROXIMATED"
    return result,t,h

def main():
    from osgeo import gdal,osr
    from dem_acquire import digest
    p=argparse.ArgumentParser()
    p.add_argument("--raster",type=Path,required=True);p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--lat",type=float,required=True);p.add_argument("--lon",type=float,required=True)
    p.add_argument("--out",type=Path,required=True);p.add_argument("--halfwidth-m",type=float,default=3000)
    a=p.parse_args()
    gdal.UseExceptions()
    rec=json.loads(a.manifest.read_text())
    if rec["status"]!="VERIFIED_RASTER" or digest(a.raster)!=rec["sha256"]:raise ValueError("Unverified source raster")
    source=gdal.Open(str(a.raster))
    px,py=gdal.ApplyGeoTransform(gdal.InvGeoTransform(source.GetGeoTransform()),a.lon,a.lat)
    ix,iy=math.floor(px),math.floor(py)
    if not (0<=ix<source.RasterXSize and 0<=iy<source.RasterYSize):raise ValueError("Point outside source")
    raw_band=source.GetRasterBand(1)
    raw=float(raw_band.ReadAsArray(ix,iy,1,1)[0,0])
    if not math.isfinite(raw) or raw==raw_band.GetNoDataValue():raise ValueError("Missing nearest source pixel")
    source=None
    d=rec["resolution_m_nominal"]
    if d not in (30,90) or a.halfwidth_m<2700 or a.halfwidth_m>6000:raise ValueError("Bounded window required")
    if not (-80<a.lat<84 and -180<=a.lon<180):raise ValueError("Invalid UTM point")
    zone=int((a.lon+180)//6)+1
    epsg=(32600 if a.lat>=0 else 32700)+zone
    lng=osr.SpatialReference();lng.ImportFromEPSG(4326);lng.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    dst=osr.SpatialReference();dst.ImportFromEPSG(epsg);dst.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    tr=osr.CoordinateTransformation(lng,dst)
    x,y,_=tr.TransformPoint(a.lon,a.lat)
    x2,y2,_=tr.TransformPoint(a.lon,a.lat+.0001)
    # True north direction in the metric grid; grid north true azimuth is negative of that.
    gamma=-math.degrees(math.atan2(x2-x,y2-y))
    k=math.ceil(a.halfwidth_m/d);size=2*k+1;half=size*d/2
    a.out.mkdir(parents=True,exist_ok=True)
    ds=gdal.Warp(str(a.out/"window.tif"),str(a.raster),format="GTiff",dstSRS=f"EPSG:{epsg}",
        outputBounds=[x-half,y-half,x+half,y+half],width=size,height=size,
        resampleAlg="bilinear",outputType=gdal.GDT_Float32,dstNodata=-9999,creationOptions=["COMPRESS=DEFLATE"])
    z=ds.ReadAsArray().astype(float);z[z==-9999]=np.nan
    if not np.isfinite(z).all():raise ValueError("Incomplete source window; supply verified mosaic with sufficient halo")
    gt=ds.GetGeoTransform();crs=ds.GetProjection();ds=None
    metrics,t,h=point_metrics(z,d,a.lat,(k,k),gamma)
    layers={**{key:v for key,v in t.items() if key!="grade"},**{key:v for key,v in h.items() if isinstance(v,np.ndarray)}}
    # Each band is named & typed float64 to preserve integer IDs; undefined stays nodata.
    stack=gdal.GetDriverByName("GTiff").Create(str(a.out/"features.tif"),size,size,len(layers),gdal.GDT_Float64,options=["COMPRESS=DEFLATE","TILED=YES"])
    stack.SetGeoTransform(gt);stack.SetProjection(crs)
    for i,(name,arr) in enumerate(layers.items(),1):
        band=stack.GetRasterBand(i);band.SetDescription(name);band.SetNoDataValue(-9999)
        band.WriteArray(np.where(np.isfinite(arr),arr,-9999).astype(float))
    stack=None
    result={"site_point":{"latitude":a.lat,"longitude":a.lon},"source_sha256":rec["sha256"],"source_tile":rec["tile_id"],
          "source_url":rec["url"],"vertical_datum":rec["vertical_datum"],"grid_epsg":epsg,"nearest_source_pixel_elevation_m":raw, "utm_resampling":"bilinear",
          "grid_north_true_azimuth_deg":gamma,"cell_m":d,"window_cells":size,"tpi_radius_m":300,"horizon_radius_m":2500,
          "status":"EXPLORATORY_MODERN_DSM_POINT_NOT_SITE_VALIDATION",
          "hydrology_status":"LOCAL_WINDOW_BOUNDARY_TRUNCATED_NOT_VALIDATED",
          "wind_status":"GEOMETRIC_DIRECTIONAL_PROXY_NOT_OBSERVED_WIND","solar_status":"GEOMETRIC_EXTRATERRESTRIAL_NOT_SURFACE_RADIATION",
          "output_hashes":{f:digest(a.out/f) for f in ("window.tif","features.tif")},"metrics":metrics}
    (a.out/"point_metrics.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print(json.dumps({key:metrics[key] for key in ("elevation_m","slope_deg","aspect_deg","tpi_m","riley_tri_m","sky_view_horizontal_approx")}))
if __name__=="__main__":main()
