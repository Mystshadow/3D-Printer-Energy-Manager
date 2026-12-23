"""Regression tests for the reported H2C repeated-print issue, time and diagnostics."""
from datetime import timedelta
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from test_engine import engine
from test_v014 import notify
import test_engine

ROOT=Path(__file__).parents[1]/"custom_components"/"printer_energy_manager"
def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/(name+".py"))
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

class RepeatedPrint(unittest.TestCase):
    def setUp(self):
        a=test_engine.Accounting();a.setUp();self.t=a.t;self.m=a.m
    def at(self,sec):
        return self.t+timedelta(seconds=sec)
    def start(self,sec,identity):
        self.m.status("running","print",None,self.at(sec),identity)
    def finish(self,sec,identity):
        self.m.status("finish","standby","finish",self.at(sec),identity)
    def test_previous_id_lingers_then_updates(self):
        self.start(0,"id:old")
        self.m.meter(10.1,self.at(120),.254)
        self.finish(120,"id:old")
        self.start(300,"id:old")
        self.m.meter(10.12,self.at(304),.254)
        self.assertEqual(self.m.identity_action("id:old",self.at(305)),"stale")
        self.m.identity("id:new",self.at(306))
        self.m.meter(10.2,self.at(480),.254)
        self.finish(480,"id:new")
        self.assertEqual(self.m.data["lifetime"]["jobs"],2)
        self.assertAlmostEqual(self.m.data["last"]["kwh"],.1)
        self.assertEqual(self.m.data["other_history"],[])
    def test_transient_id_during_start_no_spurious_outcome(self):
        self.start(0,"id:temporary")
        self.m.meter(10.002,self.at(3),.254)
        self.assertEqual(self.m.identity_action("id:actual",self.at(4)),"correct")
        self.m.identity("id:actual",self.at(4))
        self.m.meter(10.015,self.at(50),.254)
        self.finish(60,"id:actual")
        self.assertAlmostEqual(self.m.data["last"]["kwh"],.015)
        self.assertEqual(self.m.data["other_history"],[])
    def test_late_change_still_conservative(self):
        self.start(0,"id:a")
        self.m.meter(10.2,self.at(120),.254)
        self.assertEqual(self.m.identity_action("id:b",self.at(120)),"split")
        self.m.identity("id:b",self.at(120))
        self.assertEqual(self.m.data["other_history"][0]["outcome"],"interrupted")
        self.assertFalse(self.m.data["job"]["valid"])
    def test_timestamp_from_previous_print_even_without_last_id(self):
        self.start(10,"sensor.x:"+self.at(10).isoformat())
        self.finish(60,"sensor.x:"+self.at(10).isoformat())
        del self.m.data["last_job_id"]
        self.start(120,"sensor.x:"+self.at(10).isoformat())
        self.assertIsNone(self.m.data["job"]["job_id"])
        self.m.identity("sensor.x:"+self.at(120).isoformat(),self.at(121))
        self.m.meter(10.02,self.at(160),.254)
        self.finish(160,"sensor.x:"+self.at(120).isoformat())
        self.assertEqual(self.m.data["lifetime"]["jobs"],2)
        self.assertFalse(self.m.data["other_history"])
    def test_valid_restart_after_correction(self):
        self.start(0,"id:temp")
        self.m.identity("id:real",self.at(2))
        self.m.meter(10.1,self.at(50),.254)
        self.m=engine.Meter(self.m.data)
        self.m.resume(10.15,"running","print",None,self.at(60),.254,"id:real")
        self.assertTrue(self.m.data["job"]["restored"])
        self.m.meter(10.2,self.at(120),.254)
        self.finish(120,"id:real")
        self.assertAlmostEqual(self.m.data["last"]["kwh"],.2)
    def test_restart_before_id_stabilization_not_assumed_complete(self):
        self.start(0,"id:temp")
        self.m.meter(10.01,self.at(5),.254)
        self.m=engine.Meter(self.m.data)
        self.m.resume(10.02,"running","print",None,self.at(10),.254,"id:temp")
        self.assertFalse(self.m.data["job"]["valid"])
    def test_abort_after_corrected_id(self):
        self.start(0,"id:temp")
        self.m.identity("id:actual",self.at(2))
        self.m.meter(10.02,self.at(50),.254)
        self.m.status("failed","standby","failed",self.at(51),"id:actual")
        self.assertEqual(self.m.data["lifetime"]["aborted_jobs"],1)
        self.assertEqual(len(self.m.data["other_history"]),1)
        self.assertAlmostEqual(self.m.data["other_history"][0]["kwh"],.02)
    def test_times_and_balance(self):
        self.m.advance(self.at(60))
        self.start(60,"id:a")
        self.finish(180,"id:a")
        self.m.status("off","off","off",self.at(240))
        self.m.status("offline","unknown",None,self.at(300))
        b=self.m.snapshot(self.at(360))["lifetime"]
        self.assertEqual(b["standby_seconds"],120)
        self.assertEqual(b["print_seconds"],120)
        self.assertEqual(b["operating_seconds"],240)
        self.assertEqual(b["observed_seconds"],360)
        self.assertEqual(b["off_seconds"],60)
        self.assertEqual(b["unknown_seconds"],60)
        self.assertEqual(load("diagnostics").totals(b)["checks"]["time_balance_seconds"],0)
    def test_legacy_offline_default_only(self):
        c=load("const")
        old=SimpleNamespace(data={"idle_states":"idle,ready,standby,offline"},options={})
        self.assertEqual(c.entry_config(old)["idle_states"],"idle,ready,standby")
        old.options={"idle_states":"idle,offline"}
        self.assertEqual(c.entry_config(old)["idle_states"],"idle,offline")
    def test_diagnostics_no_identifiers_and_bounded(self):
        self.start(0,"secret_identity")
        self.m.metadata("private_filename",None)
        for i in range(300):
            self.m.trace(self.at(i),"notification",test=True,result="sent")
        self.assertEqual(len(self.m.data["trace"]),250)
        tracker=SimpleNamespace(snapshot=self.m.snapshot(self.at(300)),meter=self.m,pending=False,
            config={"job_id_entity":"sensor.secret","notify_action":"notify.secret_target","notify_dashboard_path":"/secret"})
        d=load("diagnostics").diagnostic_data(tracker)
        self.assertEqual(len(d["recent_events"]),250)
        self.assertNotIn("secret",json.dumps(d))
        self.assertNotIn("private_filename",json.dumps(d))
        self.assertEqual(d["current_job"]["seconds"],300)
    def test_notification_brand_and_link(self):
        job={"seconds":1800,"kwh":.1,"watts":200,"cost":.0254}
        for cfg in [{"notify_action":"notify.mobile_app_phone","notify_dashboard_path":"/test/0"},{"notify_entity":"notify.phone"}]:
            for lang in ("de","en","fr","es","it","nl","pl"):
                _,payload=notify.notification_payload("H2C",job,cfg,"EUR",lang)
                self.assertTrue(payload["message"].endswith("3D Printer Energy Manager"))
                if "notify_action" in cfg:self.assertEqual(payload["data"]["url"],"/test/0")

class AdapterRegression(unittest.TestCase):
    def test_adapter_does_not_invalidate_provisional_id(self):
        self.check_adapter_identity()

    def test_adapter_delayed_timestamp_after_running(self):
        self.check_adapter_identity(68.7, "status_first")

    def test_adapter_delayed_timestamp_before_running(self):
        self.check_adapter_identity(47.2, "id_first")

    def check_adapter_identity(self, delay=4, order=None):
        import sys
        from types import ModuleType
        from unittest.mock import patch
        # Import real adapter with only the HA imports stubbed, not its event logic.
        mods={}
        for name in ("homeassistant","homeassistant.core","homeassistant.helpers","homeassistant.helpers.event",
                     "homeassistant.helpers.storage","homeassistant.util","pem_test_adapter"):
            mods[name]=ModuleType(name)
        mods["homeassistant.core"].callback=lambda f:f
        mods["homeassistant.helpers.event"].async_track_state_change_event=lambda *a:None
        mods["homeassistant.helpers.event"].async_track_time_change=lambda *a,**kw:None
        mods["homeassistant.helpers.storage"].Store=object
        clock=SimpleNamespace(now=lambda:current[0])
        mods["homeassistant.util"].dt=clock
        mods["pem_test_adapter.engine"]=engine
        mods["pem_test_adapter.const"]=load("const")
        a=test_engine.Accounting();a.setUp()
        current=[a.t]
        with patch.dict(sys.modules,mods):
            spec=importlib.util.spec_from_file_location("pem_test_adapter.coordinator",ROOT/"coordinator.py")
            mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
            tracker=mod.Tracker.__new__(mod.Tracker)
            tracker.meter=a.m;tracker.pending=False;tracker.config={"energy_entity":"sensor.energy","status_entity":"sensor.status","job_id_entity":"sensor.id"}
            tracker.rate=.254;tracker.persist=lambda:None;tracker.publish=lambda n:None
            identity = lambda sec: "sensor.id:"+(a.t+timedelta(seconds=sec)).isoformat()
            state={"energy":10.0,"status":("prepare" if order else "running","print",None),
                   "identity":identity(0) if order else "id:temporary"}
            tracker.read_energy=lambda:state["energy"]
            tracker.read_status=lambda:state["status"]
            tracker.read_identity=lambda:state["identity"]
            def event(key,sec):
                current[0]=a.t+timedelta(seconds=sec)
                tracker.changed(SimpleNamespace(data={"entity_id":key}))
            event("sensor.status",0)
            state["energy"]=10.002
            if order == "status_first":
                state["status"]=("running","print",None)
                event("sensor.status",delay)
            state["identity"]=identity(delay) if order else "id:actual"
            event("sensor.id",delay+.004)
            if order == "id_first":
                state["status"]=("running","print",None)
                event("sensor.status",delay+.005)
            self.assertTrue(tracker.meter.data["job"]["valid"])
            self.assertFalse(tracker.meter.data["other_history"])
            state["energy"]=10.1;event("sensor.energy",120)
            state["status"]=("finish","standby","finish")
            event("sensor.status",121)
            self.assertAlmostEqual(tracker.meter.data["last"]["kwh"],.1)
            self.assertEqual(tracker.meter.data["lifetime"]["jobs"],1)
