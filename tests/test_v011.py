import importlib.util
import pathlib
import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
root = pathlib.Path(__file__).parents[1] / "custom_components/printer_energy_manager"
def load(name):
    spec=importlib.util.spec_from_file_location(name,root/(name+".py"))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
engine=load("engine")
notify=load("notifications")
class Upgrade(unittest.TestCase):
    def setUp(self):
        self.now=datetime(2026,12,15,12,0,tzinfo=ZoneInfo("Europe/Berlin"))
    def test_old_storage_preserved(self):
        m=engine.Meter()
        m.resume(10,"idle","standby","idle",self.now,.254)
        m.meter(10.5,self.now,.254)
        del m.data["power_hours"]
        new=engine.Meter(m.data)
        self.assertAlmostEqual(new.data["lifetime"]["kwh"],.5)
        self.assertEqual(new.data["power_hours"],{})
    def test_power_peak_and_pruning(self):
        m=engine.Meter()
        m.record_power(100,self.now)
        m.record_power(120,self.now+timedelta(minutes=10))
        m.record_power(30,self.now+timedelta(minutes=12))
        self.assertEqual(m.power_history(self.now)[0]["watts"],120)
        m.record_power(50,self.now+timedelta(hours=24))
        self.assertEqual(m.power_history(self.now+timedelta(hours=24))[0]["watts"],50)
        self.assertEqual(len(m.data["power_hours"]),1)
    def test_unavailable_not_zero(self):
        m=engine.Meter()
        m.record_power(None,self.now)
        self.assertEqual(m.power_history(self.now),[])
        m.record_power(0,self.now)
        self.assertEqual(m.power_history(self.now)[0]["watts"],0)
    def test_notification_precision(self):
        job=dict(seconds=1800,kwh=.12345,cost=.0313563,watts=246.9)
        title,msg=notify.print_message("H2C",job,{"precision":"2","currency":"EUR"},"EUR","de")
        self.assertIn("0,12 kWh",msg)
        self.assertIn("0,03 €",msg)
        title,msg=notify.print_message("H2C",job,{"precision":"3","currency":"EUR"},"EUR","de")
        self.assertIn("0,123 kWh",msg)
        self.assertIn("0,031 €",msg)
if __name__=="__main__":unittest.main()
