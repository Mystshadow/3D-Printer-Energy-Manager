"""Regression tests for additive operating time and forecasts."""
import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from test_v011 import engine, notify

class V012(unittest.TestCase):
    def setUp(self):
        self.t=datetime(2026,12,15,12,tzinfo=ZoneInfo("Europe/Berlin"))
        self.m=engine.Meter()
        self.m.resume(10,"idle","standby","idle",self.t,.254)

    def test_old_energy_not_used_for_standby_watts(self):
        old=engine.Meter().data
        old["baseline"]=10
        old["lifetime"]["kwh"]=old["lifetime"]["standby"]=8
        m=engine.Meter(old)
        m.resume(10,"idle","standby","idle",self.t,.254)
        self.assertIsNone(m.snapshot(self.t)["lifetime"]["standby_watts"])
        m.meter(10.02,self.t+timedelta(hours=1),.254)
        b=m.snapshot(self.t+timedelta(hours=1))["lifetime"]
        self.assertAlmostEqual(b["standby_watts"],20)
        self.assertAlmostEqual(b["standby"],8.02)
        self.assertEqual(b["standby_seconds"],3600)

    def test_split_midnight_and_monday(self):
        start=datetime(2026,12,13,23,30,tzinfo=self.t.tzinfo)
        end=start+timedelta(hours=1)
        m=engine.Meter()
        m.resume(10,"idle","standby","idle",start,.254)
        m.meter(10.02,end,.254)
        p=m.snapshot(end)["periods"]
        for k in ("day","week"):
            self.assertEqual(p[k]["previous"]["standby_seconds"],1800)
            self.assertEqual(p[k]["current"]["standby_seconds"],1800)
            self.assertIsNone(p[k]["current"]["standby_watts"])
        self.assertAlmostEqual(p["month"]["current"]["standby_watts"],20)

    def test_dst_elapsed_time(self):
        zone=self.t.tzinfo
        for date,hours in [(datetime(2026,3,29,tzinfo=zone),23),
                           (datetime(2026,10,25,tzinfo=zone),25)]:
            m=engine.Meter()
            m.resume(1,"idle","standby","idle",date,.254)
            end=date+timedelta(days=1)
            p=m.snapshot(end)["periods"]["day"]
            self.assertEqual(p["previous"]["standby_seconds"],hours*3600)

    def test_forecast_and_metadata(self):
        self.m.status("running","print",None,self.t)
        self.m.metadata("Bench",7200)
        end=self.t+timedelta(hours=1)
        self.m.meter(10.2,end,.254)
        job=self.m.snapshot(end,.254)["job"]
        self.assertAlmostEqual(job["watts"],200)
        self.assertAlmostEqual(job["cost_hour"],.0508)
        self.assertAlmostEqual(job["predicted_kwh"],.6)
        self.assertAlmostEqual(job["predicted_cost"],.1524)
        self.assertAlmostEqual(self.m.snapshot(end,.4)["job"]["predicted_cost"],.2108)
        self.m.status("finish","standby","finish",end)
        self.assertEqual(self.m.snapshot(end)["last"]["name"],"Bench")
        self.assertIsNone(self.m.snapshot(end)["job"])
        self.assertIn("📦 Bench",notify.print_message("H2C",self.m.data["last"],{},"EUR","de")[1])

    def test_missing_and_invalid_resttime(self):
        for value,unit,expected in [(1.5,"h",5400),(15,"min",900),(5,"s",5),(1,None,None),("unknown","h",None),(-1,"min",None),("01:30",None,None),(float("inf"),"h",None)]:
            self.assertEqual(engine.remaining_seconds(value,unit),expected)
        self.m.status("running","print",None,self.t)
        self.m.metadata(None,3600)
        self.assertIsNone(self.m.snapshot(self.t,.254)["job"]["predicted_cost"])
        self.m.meter(10.2,self.t+timedelta(minutes=30),.254)
        self.m.metadata(None,None)
        self.assertIsNone(self.m.snapshot(self.t+timedelta(minutes=30),.254)["job"]["predicted_cost"])

    def test_no_downtime_or_gap_forecast(self):
        self.m.status("running","print",None,self.t)
        self.m.advance(self.t+timedelta(hours=1))
        m=engine.Meter(self.m.data)
        resume=self.t+timedelta(hours=3)
        m.resume(10.5,"running","print",None,resume,.254)
        m.metadata("test",3600)
        m.meter(10.6,resume+timedelta(hours=1),.254)
        snapshot=m.snapshot(resume+timedelta(hours=1),.254)
        self.assertEqual(snapshot["lifetime"]["print_seconds"],7200)
        self.assertIsNone(snapshot["job"]["predicted_cost"])
        self.assertAlmostEqual(snapshot["lifetime"]["unknown"],.5)

    def test_average_print_hour_and_category_times(self):
        t1=self.t+timedelta(hours=1)
        self.m.meter(10.01,t1,.254)
        self.m.status("prepare","print",None,t1)
        t2=t1+timedelta(hours=2)
        self.m.meter(10.41,t2,.254)
        self.m.status("unknown","unknown",None,t2)
        t3=t2+timedelta(minutes=30)
        b=self.m.snapshot(t3)["lifetime"]
        self.assertAlmostEqual(b["standby_watts"],10)
        self.assertAlmostEqual(b["print_cost_hour"],.0508)
        self.assertEqual(b["print_seconds"],7200)
        self.assertEqual(b["standby_seconds"],3600)
        self.assertEqual(b["unknown_seconds"],1800)

    def test_unavailable_energy_interval_not_paired(self):
        self.m.meter(None,self.t+timedelta(minutes=30),.254)
        self.m.meter(11,self.t+timedelta(hours=1),.254)
        self.assertIsNone(self.m.snapshot(self.t+timedelta(hours=1))["lifetime"]["standby_watts"])
        self.m.meter(11.02,self.t+timedelta(hours=2),.254)
        self.assertAlmostEqual(self.m.snapshot(self.t+timedelta(hours=2))["lifetime"]["standby_watts"],20)

if __name__=="__main__": unittest.main()
