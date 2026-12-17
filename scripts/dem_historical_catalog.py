"""Preserve bibliographic evidence separately from modern surface geometry."""
import json
from pathlib import Path
from dem_site_analysis import write

def main(out):
    aral="https://doi.org/10.1017/S0033822200045598"
    records=[]
    for event,period,unit,start,end,value,meaning in [
        ("Aral late highstand","16th–20th centuries CE","CE",1501,2000,53,"reported highstand"),
        ("Aral Kerderi lowstand","12th–15th centuries CE","CE",1101,1500,29,"reported lowstand"),
        ("Aral early medieval highstand","4th–11th centuries CE","CE",301,1100,52,"reported highstand"),
        ("Aral approximate buried shore-bar","approx. 4500 cal BP","cal BP",4500,4500,38,"sediment elevation, not exact contemporaneous water level"),
        ("Aral shallow-water sediments","approx. 5600 cal BP","cal BP",5600,5600,44,"sediment elevation"),
        ("Aral shallow-water sediments","approx. 7200 cal BP","cal BP",7200,7200,28,"sediment elevation"),
        ("Aral shallow-water sediments","approx. 8000 cal BP","cal BP",8000,8000,26.5,"sediment elevation"),
        ("Aral near BC/AD lowstand","near BC/AD boundary","qualitative","","","","level unknown")]:
        records.append(dict(theme="Aral Sea",event=event,period=period,time_unit=unit,period_start=start,period_end=end,elevation_m_as_reported=value,interpretation=meaning,source=aral,geometry_status="NOT_SPATIALIZED",vertical_datum="not established here; no conversion to EGM2008"))
    for theme,event,period,source,interpretation in [
        ("Zarafshan","Dargom and Yanghiaryk canals south of Samarqand","2nd century CE","https://doi.org/10.2458/azu_js_rc.v54i1.15839","Geoarchaeological and radiocarbon evidence of canal development; no vector supplied"),
        ("Amu Darya","Khorezm and Chermen-yab distributary change","Late Iron Age / Antique","https://academic.oup.com/edited-volume/43506/chapter/364133181","Historical landscape and water supply context, not a mapped course"),
        ("Amu Darya / Syr Darya","Aral drainage change","Holocene","https://www.sciencedirect.com/science/article/pii/S0277379100000020","Drainage dynamics discussed in review, no individual dated channel geometry")]:
        records.append(dict(theme=theme,event=event,period=period,time_unit="qualitative",period_start="",period_end="",elevation_m_as_reported="",interpretation=interpretation,source=source,geometry_status="NOT_SPATIALIZED",vertical_datum="not applicable"))
    for theme,event in [("Syr Darya","Dated individual palaeochannel geometry"),("Zarafshan","Historic channel vector"),("Qizilqum / Qoraqum","Dated dune and desert boundaries"),("Palaeolakes","Georeferenced dated shorelines outside Aral")]:
        records.append(dict(theme=theme,event=event,period="",time_unit="",period_start="",period_end="",elevation_m_as_reported="",interpretation="No verified downloadable geometry in this release",source="",geometry_status="SOURCE_PENDING",vertical_datum=""))
    for i,r in enumerate(records,1):r["evidence_id"]=f"HIST-{i:03d}"
    write(out/"historical_landscape.csv",records)
    (out/"historical_landscape.geojson").write_text(json.dumps({"type":"FeatureCollection","features":[{"type":"Feature","id":r["evidence_id"],"geometry":None,"properties":r} for r in records]},ensure_ascii=False,indent=2))
if __name__=="__main__":
    import sys
    main(Path(sys.argv[1]))
