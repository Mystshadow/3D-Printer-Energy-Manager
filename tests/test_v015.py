"""Restart/quality/legacy tests; test data is synthetic."""
import unittest
from datetime import timedelta
from test_engine import engine
import test_engine
from test_v014 import notify
import json
from pathlib import Path

class Recovery(unittest.TestCase):
    def setUp(self):
        a=test_engine.Accounting();a.setUp();self.t=a.t;self.m=a.m

    def start(self):
        self.m.status("running","print",None,self.t,"id:a")
        self.m.meter(10.2,self.t+timedelta(minutes=30),.254)

    def test_matched_id_restart(self):
        self.start()
        self.m=engine.Meter(self.m.data)
        self.m.resume(10.5,"running","print",None,self.t+timedelta(hours=1),.254,"id:a")
        self.assertTrue(self.m.data["job"]["valid"])
        self.assertTrue(self.m.data["job"]["restored"])
        self.m.meter(10.8,self.t+timedelta(hours=2),.254)
        self.m.status("finish","standby","finish",self.t+timedelta(hours=2),"id:a")
        self.assertAlmostEqual(self.m.data["last"]["kwh"],.8)
        self.assertEqual(self.m.data["lifetime"]["jobs"],1)

    def test_different_id_no_merge(self):
        self.start()
        self.m=engine.Meter(self.m.data)
        self.m.resume(10.5,"running","print",None,self.t+timedelta(hours=1),.254,"id:b")
        self.assertFalse(self.m.data["job"]["valid"])
        self.assertAlmostEqual(self.m.data["lifetime"]["unknown"],.3)
        self.assertEqual(self.m.data["lifetime"]["interrupted_jobs"],1)
        self.m.meter(10.6,self.t+timedelta(hours=2),.254)
        self.m.status("finish","standby","finish",self.t+timedelta(hours=2),"id:b")
        self.assertAlmostEqual(self.m.data["other_history"][0]["kwh"],.1)
        self.assertEqual(self.m.data["lifetime"]["incomplete_jobs"],1)
        self.assertIsNone(self.m.data["last"])

    def test_reset_prevents_restore(self):
        self.start()
        m=engine.Meter(self.m.data)
        m.resume(.1,"running","print",None,self.t+timedelta(hours=1),.254,"id:a")
        self.assertFalse(m.data["job"]["valid"])

    def test_meter_gap_persists(self):
        self.start()
        self.m.meter(None,self.t+timedelta(minutes=35),.254)
        m=engine.Meter(self.m.data)
        m.resume(10.5,"running","print",None,self.t+timedelta(hours=1),.254,"id:a")
        self.assertFalse(m.data["job"]["valid"])

    def test_initial_partial_and_aborted(self):
        m=engine.Meter()
        m.resume(10,"running","print",None,self.t,.254,"id:a")
        m.meter(10.1,self.t+timedelta(minutes=10),.254)
        m.status("finish","standby","finish",self.t+timedelta(minutes=10),"id:a")
        m.status("running","print",None,self.t+timedelta(minutes=11),"id:b")
        m.status("failed","standby","failed",self.t+timedelta(minutes=12),"id:b")
        b=m.snapshot(self.t+timedelta(minutes=12))["lifetime"]
        self.assertEqual((b["completed_jobs"],b["incomplete_jobs"],b["aborted_jobs"],b["jobs"]),(1,1,1,0))
        self.assertIsNone(m.data["last"])

    def test_off_separate_and_legacy(self):
        self.m.meter(10.1,self.t,.254)
        self.m.status("off","off","off",self.t)
        self.m.meter(10.2,self.t+timedelta(minutes=10),.254)
        snap=self.m.snapshot(self.t+timedelta(minutes=10))
        self.assertAlmostEqual(snap["lifetime"]["standby"],.1)
        self.assertAlmostEqual(snap["lifetime"]["off"],.1)
        self.assertEqual(snap["lifetime"]["off_seconds"],600)
        self.assertAlmostEqual(snap["lifetime"]["kwh"],.2)

    def test_stale_id_not_attached_to_new_job(self):
        self.start()
        self.m.status("finish","standby","finish",self.t+timedelta(hours=1),"id:a")
        self.m.status("running","print",None,self.t+timedelta(hours=2),"id:a")
        self.assertIsNone(self.m.data["job"]["job_id"])
        self.m.identity("id:b",self.t+timedelta(hours=2))
        self.assertEqual(self.m.data["job"]["job_id"],"id:b")

    def test_test_notification_language(self):
        service,payload=notify.notification_payload("H2C",{"seconds":1800,"kwh":.1,"watts":200,"cost":.0254},
                         {"notify_action":"notify.mobile_app_phone","notify_dashboard_path":"/test/0"},"EUR","fr",test=True)
        self.assertIn("Impression terminée",payload["title"])
        self.assertIn("(TEST)",payload["title"])
        self.assertEqual(payload["data"]["url"],"/test/0")

    def test_all_translation_keys_match(self):
        root=Path(__file__).parents[1]/"custom_components"/"printer_energy_manager"/"translations"
        def keys(d):
            return {k:keys(v) for k,v in d.items()} if isinstance(d,dict) else None
        en=keys(json.loads((root/"en.json").read_text()))
        for lang in ("de","fr","es","it","nl","pl"):
            self.assertEqual(keys(json.loads((root/(lang+".json")).read_text())),en)
