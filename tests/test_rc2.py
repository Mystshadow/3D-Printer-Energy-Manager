"""Reproduce the delayed Bambu timestamp transitions reported during RC1."""
from copy import deepcopy
from datetime import timedelta
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import test_engine as te
import test_v017 as v17
engine = te.engine

class DelayedIdentity(unittest.TestCase):
    def setUp(self):
        a = te.Accounting()
        a.setUp()
        self.m, self.t = a.m, a.t

    def at(self, s):
        return self.t + timedelta(seconds=s)

    def id(self, s):
        return "sensor.start:" + self.at(s).isoformat()

    def prepare(self, raw="prepare"):
        self.m.status(raw, "print", None, self.at(0), self.id(0))

    def verify_finish(self, delay, raw="prepare", order="status_first"):
        self.prepare(raw)
        if raw == "slicing":
            self.m.status("prepare", "print", None, self.at(9), self.id(0))
        self.m.meter(10.03, self.at(delay), .254)
        if order == "status_first":
            self.m.status("running", "print", None, self.at(delay), self.id(0))
            self.assertEqual(self.m.identity(self.id(delay), self.at(delay+.004)), "correct")
        elif order == "id_first":
            self.assertEqual(self.m.identity(self.id(delay), self.at(delay+.004)), "correct")
            self.m.status("running", "print", None, self.at(delay+.005), self.id(delay))
        else:
            self.m.status("running", "print", None, self.at(delay), self.id(delay))
        self.m.meter(10.31, self.at(600), .254)
        self.m.status("finish", "standby", "finish", self.at(600), self.id(delay))
        self.assertEqual(self.m.data["lifetime"]["jobs"], 1)
        self.assertEqual(self.m.data["other_history"], [])
        self.assertAlmostEqual(self.m.data["last"]["kwh"], .31)
        self.assertAlmostEqual(self.m.data["last"]["cost"], .31*.254)

    def test_h2c_18_9_seconds(self):
        self.verify_finish(18.9)

    def test_x1c_68_7_seconds(self):
        self.verify_finish(68.7)

    def test_x1c_slicing_47_2_seconds(self):
        self.verify_finish(47.2, "slicing")

    def test_id_before_running(self):
        self.verify_finish(68.7, order="id_first")

    def test_id_at_same_status_event(self):
        self.verify_finish(68.7, order="same_event")

    def test_true_late_change_remains_split(self):
        self.prepare()
        self.m.status("running","print",None,self.at(80),self.id(0))
        self.m.identity(self.id(80),self.at(80.1))
        self.assertEqual(self.m.identity(self.id(120),self.at(120)), "split")
        self.assertFalse(self.m.data["job"]["valid"])

    def test_pause_resume_does_not_reopen_window(self):
        self.prepare()
        self.m.status("running","print",None,self.at(80),self.id(0))
        self.m.identity(self.id(80),self.at(80.1))
        self.m.status("pause","print",None,self.at(85),self.id(80))
        self.m.status("running","print",None,self.at(90),self.id(80))
        self.assertEqual(self.m.identity(self.id(91),self.at(91)), "split")

    def test_arbitrary_id_after_long_preparation_not_merged(self):
        self.m.status("prepare","print",None,self.at(0),"id:one")
        self.m.status("running","print",None,self.at(80),"id:one")
        self.assertEqual(self.m.identity("id:two",self.at(81)), "split")

    def test_offline_stays_conservative_and_diagnosed(self):
        self.prepare()
        self.m.status("running","print",None,self.at(80),self.id(0))
        self.m.identity(self.id(80),self.at(80.1))
        self.m.status("offline","unknown",None,self.at(100),self.id(80))
        self.m.meter(10.1,self.at(108),.254)
        self.m.status("running","print",None,self.at(108),self.id(80))
        self.m.status("finish","standby","finish",self.at(200),self.id(80))
        self.assertEqual(self.m.data["last_outcome"]["outcome"],"incomplete")
        self.assertTrue(any(x.get("reason")=="status_unknown" for x in self.m.data["trace"]))

    def test_reboot_in_preparation_not_verified(self):
        self.prepare()
        self.m.meter(10.01,self.at(60),.254)
        self.m=engine.Meter(self.m.data)
        self.m.resume(10.02,"prepare","print",None,self.at(70),.254,self.id(0))
        self.assertFalse(self.m.data["job"]["valid"])

    def test_old_schema_history_unchanged(self):
        self.m.status("running","print",None,self.at(0),"id:a")
        self.m.meter(10.2,self.at(120),.254)
        self.m.status("finish","standby","finish",self.at(120),"id:a")
        saved=deepcopy(self.m.data)
        # RC1 persisted schema does not contain startup phase properties.
        new=engine.Meter(saved)
        new.resume(10.2,"finish","standby","finish",self.at(150),.254,"id:a")
        self.assertEqual(new.data["history"],saved["history"])
        self.assertEqual(new.data["lifetime"]["jobs"],1)
        self.assertAlmostEqual(new.data["lifetime"]["kwh"],.2)

class Suggestion(unittest.IsolatedAsyncioTestCase):
    setUp = v17.Flow.setUp

    async def test_only_same_printer_timestamp_suggested(self):
        from homeassistant.helpers import entity_registry as er
        status=SimpleNamespace(platform="bambu_lab",device_id="printer1")
        def candidate(e, **overrides):
            return SimpleNamespace(**({"entity_id":e,"platform":"bambu_lab","disabled_by":None,
                "translation_key":"start_time","unique_id":"serial_start_time",
                "original_device_class":"timestamp"} | overrides))
        rows=[candidate("sensor.start"),candidate("sensor.disabled",disabled_by="user"),
              candidate("sensor.other",platform="other"),candidate("sensor.end",translation_key="end_time",unique_id="serial_end_time")]
        registry=SimpleNamespace(async_get=lambda entity:status)
        with patch.object(er,"async_get",return_value=registry),patch.object(er,"async_entries_for_device",create=True,side_effect=lambda r,d:rows if d=="printer1" else []):
            self.assertEqual(self.f.suggested_job_id(self.flow.hass,"sensor.status"),"sensor.start")
            rows.append(candidate("sensor.second"))
            self.assertEqual(self.f.suggested_job_id(self.flow.hass,"sensor.status"),"")
            status.platform="other"
            self.assertEqual(self.f.suggested_job_id(self.flow.hass,"sensor.status"),"")
