import json
import unittest
from datetime import date
from scripts.era5_recovery_pilot import UNITS, dates, chunks, EXPECTED, validate

class PilotTest(unittest.TestCase):
    def setUp(self):
        self.lo=date(1950,1,1);self.hi=date(1950,1,2)
        self.site=dict(lat=43.24,lon=58.67)
        self.g=dict(latitude=43.25,longitude=58.75,utc_offset_seconds=0,daily_units=UNITS.copy(),
                    daily=dict(time=dates(self.lo,self.hi),**{k:[0,0] for k in UNITS}))
        self.g["daily"]["surface_pressure_mean"]=[1000,1000]
    def check(self): return validate(json.dumps(self.g),self.site,self.lo,self.hi)
    def test_calendar(self): self.assertEqual(sum(len(dates(a,b)) for a,b in chunks()),EXPECTED)
    def test_null_preserved(self):
        self.g["daily"]["snow_depth_mean"]=[None,None]
        self.assertEqual(self.check()["daily"]["snow_depth_mean"],[None,None])
    def test_duplicate_date(self):
        self.g["daily"]["time"]=[str(self.lo)]*2
        with self.assertRaises(ValueError): self.check()
    def test_unit(self):
        self.g["daily_units"]["precipitation_sum"]="inch"
        with self.assertRaises(ValueError): self.check()
    def test_negative_rain(self):
        self.g["daily"]["precipitation_sum"]=[-1,0]
        with self.assertRaises(ValueError): self.check()
    def test_inverted_temperature(self):
        self.g["daily"]["temperature_2m_min"]=[1,0]
        with self.assertRaises(ValueError): self.check()
    def test_coordinate(self):
        self.g["latitude"]=10
        with self.assertRaises(ValueError): self.check()
    def test_nonfinite(self):
        self.g["daily"]["snow_depth_mean"]=[float("nan"),0]
        with self.assertRaises(ValueError): self.check()
