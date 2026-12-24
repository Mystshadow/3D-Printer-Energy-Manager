"""RC3 regressions: anonymized relative timings and meter values, no source IDs."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
import test_engine
import test_v017 as v17

engine = test_engine.engine
c = v17.c


class Replay:
    """Real adapter and engine, HA state/event/clock/storage interfaces mocked."""
    def __init__(self, case, start=None):
        self.now = start or datetime(2026, 1, 3, 10, 0, tzinfo=timezone.utc)
        self.start = self.now
        mods={n:ModuleType(n) for n in ("homeassistant","homeassistant.core","homeassistant.helpers",
            "homeassistant.helpers.event","homeassistant.helpers.storage","homeassistant.util","pem017")}
        mods["homeassistant.core"].callback=lambda f:f
        mods["homeassistant.helpers.event"].async_track_state_change_event=lambda *a:None
        mods["homeassistant.helpers.event"].async_track_time_change=lambda *a,**kw:None
        mods["homeassistant.helpers.storage"].Store=object
        mods["homeassistant.util"].dt=SimpleNamespace(now=lambda:self.now)
        mods["pem017.const"]=c
        mods["pem017.engine"]=engine
        patcher=patch.dict(sys.modules,mods)
        patcher.start()
        case.addCleanup(patcher.stop)
        cls=v17.module("coordinator").Tracker
        self.tr=cls.__new__(cls)
        tr=self.tr
        tr.config={**c.DEFAULTS,"energy_entity":"sensor.energy","status_entity":"sensor.status",
                   "job_id_entity":"sensor.id","switch_entity":"switch.printer",
                   "power_entity":"sensor.power","name_entity":"sensor.name"}
        tr.meter=engine.Meter()
        tr.pending=False
        tr.rate=.35
        tr.listeners=set()
        tr.persist=lambda:None
        self.timers=[]
        self.states={}
        tr.hass=SimpleNamespace(states=self.states,loop=SimpleNamespace(call_later=self.call_later))
        for e,v in (("sensor.energy",10),("sensor.status","idle"),("sensor.id","unknown"),
                    ("switch.printer","on"),("sensor.power",20),("sensor.name","example")):
            self.states[e]=self.state(e,v)
        tr.meter.resume(tr.read_energy(),*tr.read_status(),self.now,tr.rate,tr.read_identity())
        tr.publish(self.now)

    def state(self,e,value):
        attr={"unit_of_measurement":"kWh"} if e=="sensor.energy" else ({"unit_of_measurement":"W"} if e=="sensor.power" else {})
        return SimpleNamespace(state=str(value),attributes=attr,last_changed=self.now,last_updated=self.now)

    def call_later(self, delay, callback):
        timer=SimpleNamespace(at=self.now+timedelta(seconds=delay),callback=callback,cancelled=False)
        def cancel():timer.cancelled=True
        timer.cancel=cancel
        self.timers.append(timer)
        return timer

    def go(self,seconds):
        to=self.start+timedelta(seconds=seconds)
        for timer in self.timers:
            if not timer.cancelled and timer.at<=to:
                self.now=timer.at
                timer.cancelled=True
                timer.callback()
        self.now=to

    def event(self,sec,e,value):
        self.go(sec)
        old=self.states.get(e)
        new=self.state(e,value)
        self.states[e]=new
        self.tr.changed(SimpleNamespace(data={"entity_id":e,"old_state":old,"new_state":new}))

    def id(self,sec,stamp):
        self.event(sec,"sensor.id",(self.start+timedelta(seconds=stamp)).isoformat())

    def running(self):
        self.event(1,"sensor.status","prepare")
        self.id(1.01,1)
        self.event(10,"sensor.status","running")
        self.event(30,"sensor.energy",10.01)

    def gap(self):
        self.event(40,"sensor.status","offline")

    def finish(self,sec=150):
        self.event(sec-1,"sensor.energy",10.10)
        self.event(sec,"sensor.status","finish")

    def events(self,name):
        return [v for v in self.tr.meter.data["trace"] if v["event"]==name]


class ActualTiming(unittest.TestCase):
    def test_rounding_before_ha_observed_start_three_recordings(self):
        # Seconds since the reported minute, derived from three real transitions.
        for begin,corrected,delay in [(44.889,42,68.743),(18.762,16,47.249),(38.783,31,299.894)]:
            with self.subTest(begin=begin):
                r=Replay(self)
                r.event(begin,"sensor.status","prepare")
                r.id(begin+.011,0)
                r.event(begin+delay,"sensor.status","running")
                r.id(begin+delay+.004,corrected)
                r.event(begin+delay+1,"sensor.energy",10.02)
                self.assertTrue(r.tr.meter.data["job"]["valid"])
                self.assertEqual(r.tr.meter.data["other_history"],[])
                self.assertEqual(r.events("identity")[-1]["decision"],"correct")
                r.finish(begin+delay+100)
                self.assertEqual(r.tr.meter.data["last"]["outcome"],"complete")
                self.assertAlmostEqual(r.tr.meter.data["last"]["kwh"],.1)

    def test_nonrounded_old_timestamp_is_not_merged(self):
        r=Replay(self)
        r.event(40,"sensor.status","prepare")
        r.id(40.01,5)
        r.event(340,"sensor.status","running")
        r.id(340.004,32)
        self.assertFalse(r.tr.meter.data["job"]["valid"])
        self.assertEqual(r.events("identity")[-1]["decision"],"split")
        self.assertEqual(r.events("job_invalidated")[-1]["reason"],"identity_changed")

    def test_combined_real_pattern(self):
        r=Replay(self)
        # Preserve event offsets and meter steps, omit real date/IDs/filenames.
        r.event(38.783,"sensor.status","prepare")
        r.id(38.794,0)
        r.event(338.677,"sensor.status","running")
        r.id(338.681,31)
        r.event(352.732,"sensor.energy",10.01)
        r.event(405.656,"sensor.status","offline")
        r.event(408.417,"sensor.status","running")
        r.event(438.259,"sensor.energy",10.02)
        r.event(3130.333,"sensor.energy",10.09)
        r.event(3401.475,"sensor.status","offline")
        r.event(3410.088,"sensor.power",106)
        r.event(3439.971,"sensor.power",132)
        r.event(3469.763,"sensor.power",109)
        r.event(3482.391,"sensor.status","running")
        r.event(3545.023,"sensor.energy",10.10)
        r.event(39421.200,"sensor.energy",10.91)
        r.event(39604.403,"sensor.status","finish")
        self.assertEqual(r.tr.meter.data["lifetime"]["jobs"],1)
        self.assertEqual(r.tr.meter.data["other_history"],[])
        self.assertAlmostEqual(r.tr.meter.data["last"]["kwh"],.91)
        self.assertAlmostEqual(r.tr.meter.data["last"]["cost"],.3185)
        self.assertEqual([x["decision"] for x in r.events("status_gap_resolved")],["bridged","bridged"])


class Continuity(unittest.TestCase):
    def setUp(self):
        self.r=Replay(self)
        self.r.running()

    def test_pending_freezes_committed_categories_and_restart_conservative(self):
        r=self.r
        r.gap()
        r.event(50,"sensor.energy",10.03)
        self.assertTrue(r.tr.snapshot["status_gap_pending"])
        self.assertFalse(r.tr.snapshot["job"]["valid"])
        self.assertAlmostEqual(r.tr.snapshot["lifetime"]["kwh"],.01)
        self.assertAlmostEqual(r.tr.meter.data["lifetime"]["unknown"],.02)
        saved=deepcopy(r.tr.meter.data)
        m=engine.Meter(saved)
        m.resume(10.03,"running","print",None,r.now+timedelta(seconds=1),.35,r.tr.read_identity())
        self.assertFalse(m.data["job"]["valid"])
        r.event(60,"sensor.status","running")
        self.assertNotIn("status_gap_pending",r.tr.snapshot)
        self.assertTrue(r.tr.meter.data["job"]["valid"])
        self.assertAlmostEqual(r.tr.snapshot["lifetime"]["unknown"],0)
        self.assertAlmostEqual(r.tr.snapshot["lifetime"]["print"],.03)
        r.finish()
        self.assertAlmostEqual(r.tr.meter.data["last"]["kwh"],.1)

    def test_timeout_without_any_event(self):
        r=self.r;r.gap()
        r.go(161)
        self.assertIsNone(r.tr._status_gap)
        self.assertEqual(r.events("status_gap_resolved")[-1]["reason"],"timeout")
        r.event(162,"sensor.status","running")
        r.finish(200)
        self.assertEqual(r.tr.meter.data["last_outcome"]["outcome"],"incomplete")

    def test_switch_off(self):
        r=self.r;r.gap();r.event(50,"switch.printer","off")
        self.assertEqual(r.events("status_gap_resolved")[-1]["reason"],"switch_not_on")
        self.assertEqual(r.tr.meter.data["last_outcome"]["outcome"],"interrupted")

    def test_identity_change(self):
        r=self.r;r.gap();r.id(50,50)
        self.assertEqual(r.events("status_gap_resolved")[-1]["reason"],"identity_unverified")
        r.event(60,"sensor.status","running")
        r.finish()
        self.assertEqual(r.tr.meter.data["last_outcome"]["outcome"],"incomplete")

    def test_missing_identity(self):
        r=self.r;r.gap();r.event(50,"sensor.id","unavailable")
        self.assertEqual(r.events("status_gap_resolved")[-1]["reason"],"identity_unverified")

    def test_name_change(self):
        r=self.r;r.gap();r.event(50,"sensor.name","different")
        self.assertEqual(r.events("status_gap_resolved")[-1]["reason"],"identity_unverified")

    def test_meter_unavailable(self):
        r=self.r;r.gap();r.event(50,"sensor.energy","unavailable")
        self.assertEqual(r.events("status_gap_resolved")[-1]["reason"],"meter_unverified")
        r.event(51,"sensor.energy",10.02);r.event(60,"sensor.status","running");r.finish()
        self.assertEqual(r.tr.meter.data["last_outcome"]["outcome"],"incomplete")

    def test_meter_reset(self):
        r=self.r;r.gap();r.event(50,"sensor.energy",0)
        self.assertEqual(r.events("status_gap_resolved")[-1]["reason"],"meter_unverified")
        self.assertEqual(r.tr.meter.data["meter_gaps"],1)

    def test_unobserved_terminal_not_bridged(self):
        r=self.r;r.gap();r.event(50,"sensor.status","finish")
        self.assertEqual(r.events("status_gap_resolved")[-1]["reason"],"status_changed")
        self.assertEqual(r.tr.meter.data["last_outcome"]["outcome"],"incomplete")

    def test_no_switch_no_bridge(self):
        r=self.r;r.tr.config["switch_entity"]=""
        r.gap()
        self.assertFalse(getattr(r.tr,"_status_gap",None))
        self.assertFalse(r.tr.meter.data["job"]["valid"])

    def test_multiple_intervals_and_midnight_balanced(self):
        r=Replay(self,datetime(2026,1,3,23,59,0,tzinfo=timezone.utc))
        r.running();r.gap()
        r.event(55,"sensor.energy",10.02)
        r.event(65,"sensor.energy",10.03)
        r.event(70,"sensor.status","running")
        r.finish()
        b=r.tr.meter.data["buckets"]["day"]
        self.assertAlmostEqual(b["2026-01-03"]["print"],.02)
        self.assertAlmostEqual(b["2026-01-04"]["print"],.08)
        self.assertEqual(b["2026-01-03"]["print_seconds"],59)
        self.assertEqual(b["2026-01-04"]["print_seconds"],90)
        for bucket in [*b.values(),r.tr.meter.data["lifetime"]]:
            self.assertAlmostEqual(bucket["kwh"],sum(bucket.get(k,0) for k in engine.CATEGORIES))
            self.assertAlmostEqual(bucket["observed_seconds"],sum(bucket[k+"_seconds"] for k in engine.CATEGORIES))

class ImageFlow(unittest.IsolatedAsyncioTestCase):
    setUp = v17.Flow.setUp
    start = v17.Flow.start
    async def test_optional_image_and_removal(self):
        await self.start()
        await self.flow.async_step_energy({"energy_entity":"sensor.energy","price":.35,"precision":"2"})
        form=await self.flow.async_step_details()
        self.assertEqual(form["data_schema"]["image_entity"]["domain"],"image")
        await self.flow.async_step_details({"image_entity":"image.cover"})
        self.assertEqual(self.flow._pem_values["image_entity"],"image.cover")
        opts=self.f.OptionsFlow()
        opts.hass=self.flow.hass
        opts.config_entry=SimpleNamespace(data={**c.DEFAULTS,"status_entity":"sensor.status","image_entity":"image.cover"},options={})
        inp={"price":.35,"precision":"2","status_profile":"auto","notify_target":self.f.OFF}
        result=await opts.async_step_init(inp)
        self.assertTrue(result["created"])
        self.assertEqual(result["data"]["image_entity"],"")

    async def test_same_device_image_suggestion(self):
        from homeassistant.helpers import entity_registry as er
        status=SimpleNamespace(platform="bambu_lab",device_id="printer")
        def candidate(e, **overrides):
            return SimpleNamespace(**({"entity_id":e,"platform":"bambu_lab","disabled_by":None,
                "translation_key":"cover_image","unique_id":"unit_cover_image"} | overrides))
        rows=[candidate("image.cover"),candidate("image.disabled",disabled_by="user"),
              candidate("image.other",platform="other"),candidate("sensor.cover")]
        registry=SimpleNamespace(async_get=lambda entity:status)
        with patch.object(er,"async_get",return_value=registry),patch.object(er,"async_entries_for_device",create=True,side_effect=lambda r,d:rows if d=="printer" else []):
            self.assertEqual(self.f.suggested_image(self.flow.hass,"sensor.status"),"image.cover")
            rows.append(candidate("image.second"))
            self.assertEqual(self.f.suggested_image(self.flow.hass,"sensor.status"),"")
