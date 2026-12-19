"""Standard-library tests for the standalone accounting engine."""
import importlib.util
import pathlib
import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
p = pathlib.Path(__file__).parents[1] / "custom_components/printer_energy_manager/engine.py"
spec = importlib.util.spec_from_file_location("pem_engine", p)
engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)

class Accounting(unittest.TestCase):
    def setUp(self):
        self.t = datetime(2026,12,13,22,0,tzinfo=ZoneInfo("Europe/Berlin"))
        self.m = engine.Meter()
        self.m.resume(10,"idle","standby","idle",self.t,.254)

    def test_baseline_not_total(self):
        self.assertEqual(self.m.snapshot(self.t)["lifetime"]["kwh"],0)
        self.m.meter(10.2,self.t,.254)
        self.assertAlmostEqual(self.m.snapshot(self.t)["lifetime"]["standby"],.2)

    def test_complete_print(self):
        self.m.status("prepare","print",None,self.t)
        self.m.meter(10.3,self.t+timedelta(hours=2),.254)
        self.m.status("finish","standby","finish",self.t+timedelta(hours=2))
        last=self.m.snapshot(self.t+timedelta(hours=2))["last"]
        self.assertAlmostEqual(last["kwh"],.3)
        self.assertAlmostEqual(last["cost"],.0762)
        self.assertAlmostEqual(last["watts"],150)
        self.assertEqual(self.m.data["lifetime"]["jobs"],1)

    def test_pause_no_reset(self):
        self.m.status("prepare","print",None,self.t)
        self.m.meter(10.1,self.t,.254)
        self.m.status("pause","print",None,self.t)
        self.m.meter(10.2,self.t,.254)
        self.m.status("running","print",None,self.t)
        self.m.status("finish","standby","finish",self.t+timedelta(hours=1))
        self.assertAlmostEqual(self.m.data["last"]["kwh"],.2)

    def test_midnight_and_monday(self):
        self.m.status("running","print",None,self.t)
        self.m.meter(10.5,self.t+timedelta(hours=1),.254)
        end=self.t+timedelta(hours=3)
        self.m.advance(end)
        self.m.meter(11,end,.254)
        self.m.status("finish","standby","finish",end)
        s=self.m.snapshot(end)
        self.assertAlmostEqual(s["periods"]["day"]["current"]["kwh"],.5)
        self.assertAlmostEqual(s["periods"]["day"]["previous"]["kwh"],.5)
        self.assertAlmostEqual(s["periods"]["week"]["previous"]["kwh"],.5)
        self.assertAlmostEqual(s["last"]["kwh"],1)
        self.assertEqual(s["periods"]["day"]["current"]["jobs"],1)
        self.assertAlmostEqual(s["periods"]["day"]["current"]["job_kwh"],1)

    def test_counter_reset(self):
        self.m.status("running","print",None,self.t)
        self.m.meter(10.1,self.t,.254)
        self.m.meter(0,self.t,.254)
        self.m.meter(.1,self.t,.254)
        self.m.status("finish","standby","finish",self.t+timedelta(hours=1))
        self.assertIsNone(self.m.data["last"])
        self.assertAlmostEqual(self.m.data["lifetime"]["kwh"],.2)

    def test_unavailable_energy(self):
        self.m.status("running","print",None,self.t)
        self.m.meter(None,self.t,.254)
        self.m.meter(10.5,self.t,.254)
        self.assertAlmostEqual(self.m.data["lifetime"]["unknown"],.5)
        self.m.status("finish","standby","finish",self.t+timedelta(hours=1))
        self.assertIsNone(self.m.data["last"])

    def test_unknown_status(self):
        self.m.status("unknown","unknown",None,self.t)
        self.m.meter(10.2,self.t,.254)
        self.assertAlmostEqual(self.m.data["lifetime"]["unknown"],.2)

    def test_failed_print_not_counted(self):
        self.m.status("running","print",None,self.t)
        self.m.meter(10.2,self.t,.254)
        self.m.status("failed","standby","failed",self.t+timedelta(hours=1))
        self.assertEqual(self.m.data["lifetime"]["jobs"],0)
        self.assertAlmostEqual(self.m.data["lifetime"]["print"],.2)

    def test_restart_unknown_gap(self):
        self.m.status("running","print",None,self.t)
        self.m.meter(10.3,self.t,.254)
        restored=engine.Meter(self.m.data)
        restored.resume(10.7,"running","print",None,self.t+timedelta(hours=1),.254)
        self.assertAlmostEqual(restored.data["lifetime"]["unknown"],.4)
        restored.status("finish","standby","finish",self.t+timedelta(hours=2))
        self.assertIsNone(restored.data["last"])
        self.assertAlmostEqual(restored.data["lifetime"]["kwh"],.7)

    def test_price_changes_only_new_usage(self):
        self.m.meter(11,self.t,.2)
        self.m.meter(12,self.t,.3)
        self.assertAlmostEqual(self.m.data["lifetime"]["cost"],.5)

    def test_month_year_previous(self):
        a=datetime(2026,12,31,23,0,tzinfo=self.t.tzinfo)
        b=a+timedelta(hours=2)
        m=engine.Meter()
        m.resume(1,"idle","standby","idle",a,.254)
        m.meter(2,a,.254)
        m.meter(3,b,.254)
        s=m.snapshot(b)
        for period in ("month","year"):
            self.assertEqual(s["periods"][period]["previous"]["kwh"],1)
            self.assertEqual(s["periods"][period]["current"]["kwh"],1)

    def test_no_fake_previous(self):
        self.assertIsNone(self.m.snapshot(self.t)["periods"]["year"]["previous"])

    def test_partial_job_on_install(self):
        m=engine.Meter()
        m.resume(5,"running","print",None,self.t,.254)
        m.meter(6,self.t,.254)
        m.status("finish","standby","finish",self.t+timedelta(hours=1))
        self.assertIsNone(m.data["last"])

    def test_units(self):
        self.assertEqual(engine.energy_kwh(1000,"Wh"),1)
        self.assertEqual(engine.energy_kwh(1,"MWh"),1000)
        self.assertIsNone(engine.energy_kwh("unknown","kWh"))
        self.assertIsNone(engine.energy_kwh("NaN","kWh"))
        self.assertIsNone(engine.energy_kwh(10,"W"))
        self.assertEqual(engine.power_w(.5,"kW"),500)

    def test_two_independent_printers(self):
        other=engine.Meter()
        other.resume(90,"idle","standby","idle",self.t,.254)
        self.m.meter(11,self.t,.254)
        self.assertEqual(other.data["lifetime"]["kwh"],0)

if __name__=="__main__":
    unittest.main()
