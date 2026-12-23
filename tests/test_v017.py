"""Regression tests for the guided setup, read-only switch and resource management."""
from datetime import timedelta
import importlib.util
import json
from pathlib import Path
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import patch
import test_engine
from test_v016 import load

ROOT = Path(__file__).parents[1] / "custom_components" / "printer_energy_manager"
c = load("const")
engine = test_engine.engine


def module(name, package="pem017"):
    spec = importlib.util.spec_from_file_location(package+"."+name, ROOT/(name+".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Profiles(unittest.TestCase):
    def test_preset_and_unknown(self):
        for raw, category in [("prepare","print"),("running","print"),("paused","print"),
                              ("finish","standby"),("idle","standby"),("failed","standby"),
                              ("offline","unknown"),("unknown","unknown"),("off","off"),
                              ("unexpected","unknown")]:
            self.assertEqual(c.classify_status(raw, c.PRESETS)[1], category)
        self.assertEqual(c.unmapped_states(["running","idle","unavailable","offline","special"], c.PRESETS), ["special"])

    def test_power_switch_priority(self):
        for raw in ("running","finish","idle","offline","unavailable"):
            self.assertEqual(c.classify_status(raw,c.PRESETS,"off"), ("off","off","off"))
        for switch in ("on","unavailable","not_configured"):
            self.assertEqual(c.classify_status("offline",c.PRESETS,switch)[1], "unknown")
            self.assertEqual(c.classify_status("running",c.PRESETS,switch)[1], "print")

    def test_preserve_old_custom(self):
        config = c.entry_config(SimpleNamespace(data={"active_states":"working"},options={}))
        self.assertEqual(c.status_profile(config),"custom")
        self.assertEqual(c.classify_status("working",config)[1],"print")

    def test_switch_accounting_at_transition(self):
        a=test_engine.Accounting();a.setUp()
        m,t=a.m,a.t
        def event(sec,raw,switch,kwh):
            now=t+timedelta(seconds=sec)
            m.meter(kwh,now,.254)
            m.status(*c.classify_status(raw,c.PRESETS,switch),now)
        event(60,"idle","off",10.001)
        event(660,"offline","off",10.001)
        event(720,"offline","on",10.001)
        event(780,"idle","on",10.002)
        b=m.snapshot(t+timedelta(seconds=840))["lifetime"]
        self.assertEqual(b["off_seconds"],660)
        self.assertEqual(b["standby_seconds"],120)
        self.assertEqual(b["unknown_seconds"],60)
        self.assertEqual(b["operating_seconds"],120)
        self.assertAlmostEqual(b["kwh"],.002)
        self.assertAlmostEqual(b["standby"],.001)
        self.assertAlmostEqual(b["unknown"],.001)

    def test_power_off_during_job_is_not_success(self):
        a=test_engine.Accounting();a.setUp()
        a.m.status("running","print",None,a.t,"job:a")
        a.m.meter(10.03,a.t+timedelta(seconds=60),.254)
        a.m.status(*c.classify_status("finish",c.PRESETS,"off"),a.t+timedelta(seconds=60),"job:a")
        self.assertEqual(a.m.data["lifetime"]["jobs"],0)
        self.assertEqual(a.m.data["other_history"][0]["outcome"],"interrupted")


class FakeCollection:
    def __init__(self,items=()):
        self.items=[dict(i) for i in items]
        self.loaded=False
        self.loads=0
        self.writes=0
    async def async_load(self):
        self.loads+=1
    def async_items(self):
        if not self.loaded:
            raise RuntimeError("Not loaded")
        return self.items.copy()
    async def async_create_item(self, item):
        self.writes+=1
        self.items.append({"id":"new",**item})
    async def async_update_item(self, id, item):
        self.writes+=1
        next(i for i in self.items if i["id"]==id).update(item)
    async def async_delete_item(self, id):
        self.writes+=1
        self.items=[i for i in self.items if i["id"]!=id]


class Resources(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.modules=patch.dict(sys.modules,{"pem017.const":c,"pem017":ModuleType("pem017")})
        self.modules.start()
        self.addCleanup(self.modules.stop)
        self.r=module("dashboard_resources")

    async def test_register_once_and_idempotent(self):
        col=FakeCollection([{"id":"other","url":"/local/card.js","type":"module"}])
        self.assertEqual(await self.r.sync_collection(col),"registered")
        self.assertEqual(await self.r.sync_collection(col),"current")
        self.assertEqual(col.loads,1)
        self.assertEqual(col.writes,1)
        self.assertEqual(col.items[0]["url"],"/local/card.js")

    async def test_upgrade_duplicate_and_unrelated_url(self):
        col=FakeCollection([
            {"id":"old","url":self.r.CARD_PATH+"?v=0.1.6","res_type":"module"},
            {"id":"dup","url":self.r.CARD_PATH,"res_type":"module"},
            {"id":"external","url":"https://some.host"+self.r.CARD_PATH,"res_type":"module"},
            {"id":"other","url":"/local/card.js?version=1","res_type":"module"},
        ])
        self.assertEqual(await self.r.sync_collection(col),"updated")
        self.assertEqual(col.items[0]["id"],"old")
        self.assertEqual(col.items[0]["url"],self.r.CARD_URL)
        self.assertEqual({i["id"] for i in col.items},{"old","external","other"})

    async def test_yaml_mode_no_write(self):
        col=FakeCollection()
        mod=ModuleType("homeassistant.components.lovelace");mod.LOVELACE_DATA="lovelace"
        hass=SimpleNamespace(data={"lovelace":SimpleNamespace(resource_mode="yaml",resources=col)})
        with patch.dict(sys.modules,{"homeassistant.components.lovelace":mod}):
            self.assertEqual(await self.r.ensure_resource(hass),"yaml_manual")
        self.assertEqual(col.writes,0)

    async def test_parallel_entries(self):
        import asyncio
        col=FakeCollection()
        mod=ModuleType("homeassistant.components.lovelace");mod.LOVELACE_DATA="lovelace"
        hass=SimpleNamespace(data={"lovelace":SimpleNamespace(resource_mode="storage",resources=col)})
        with patch.dict(sys.modules,{"homeassistant.components.lovelace":mod}):
            self.assertEqual(set(await asyncio.gather(self.r.ensure_resource(hass),self.r.ensure_resource(hass))),{"registered","current"})
        self.assertEqual(len(col.items),1)


class Adapter(unittest.TestCase):
    def test_off_event_and_stale_status_on_power_up(self):
        names=("homeassistant","homeassistant.core","homeassistant.helpers","homeassistant.helpers.event",
               "homeassistant.helpers.storage","homeassistant.util","pem017")
        mods={n:ModuleType(n) for n in names}
        mods["homeassistant.core"].callback=lambda f:f
        mods["homeassistant.helpers.event"].async_track_state_change_event=lambda *a:None
        mods["homeassistant.helpers.event"].async_track_time_change=lambda *a,**kw:None
        mods["homeassistant.helpers.storage"].Store=object
        a=test_engine.Accounting();a.setUp()
        current=[a.t]
        mods["homeassistant.util"].dt=SimpleNamespace(now=lambda:current[0])
        mods["pem017.const"]=c;mods["pem017.engine"]=engine
        with patch.dict(sys.modules,mods):
            co=module("coordinator")
            tr=co.Tracker.__new__(co.Tracker)
            tr.meter=a.m;tr.pending=False;tr.config=dict(c.DEFAULTS,status_entity="sensor.status",energy_entity="sensor.energy",switch_entity="switch.printer")
            tr.rate=.254;tr.persist=lambda:None;tr.publish=lambda n:None
            tr.read_energy=lambda:10.0;tr.read_identity=lambda:None
            def state(value):
                return SimpleNamespace(state=value,attributes={},last_changed=current[0],last_updated=current[0])
            src={"sensor.status":state("running"),"switch.printer":state("on")}
            tr.hass=SimpleNamespace(states=src)
            def event(entity,value,secs):
                current[0]=a.t+timedelta(seconds=secs)
                old=src[entity];new=state(value);src[entity]=new
                tr.changed(SimpleNamespace(data={"entity_id":entity,"old_state":old,"new_state":new}))
            event("switch.printer","off",10)
            self.assertEqual(tr.meter.data["category"],"off")
            event("switch.printer","on",70)
            self.assertEqual(tr.meter.data["category"],"unknown")
            self.assertIsNone(tr.meter.data["job"])
            event("sensor.status","idle",75)
            self.assertEqual(tr.meter.data["category"],"standby")
            self.assertEqual(tr.meter.snapshot(current[0])["lifetime"]["off_seconds"],60)


class Flow(unittest.IsolatedAsyncioTestCase):
    """Mock HA/voluptuous APIs: tests actual flow transitions, not real HA validation."""
    def setUp(self):
        class Base:
            def __init_subclass__(cls, **kwargs): super().__init_subclass__()
            @property
            def source(self):
                """Match HA FlowHandler's read-only property."""
                return "user"
            def async_show_form(self, **kw): return kw
            async def async_set_unique_id(self, uid): self.uid=uid
            def _abort_if_unique_id_configured(self): pass
            def async_create_entry(self, **kw): return {"created":True,**kw}
        mods={name:ModuleType(name) for name in ("homeassistant","voluptuous","homeassistant.config_entries","homeassistant.helpers","pem017")}
        mods["homeassistant"].config_entries=mods["homeassistant.config_entries"]
        mods["homeassistant.config_entries"].ConfigFlow=Base
        mods["homeassistant.config_entries"].OptionsFlow=Base
        vk=mods["voluptuous"]
        vk.Required=vk.Optional=lambda key,**kwargs:key
        vk.Schema=lambda x:x
        vk.All=lambda *x:x
        vk.Coerce=vk.Range=lambda *a,**kw:kw
        sel=SimpleNamespace(EntitySelector=lambda x:x,EntitySelectorConfig=lambda **x:x,
                            SelectSelector=lambda x:x,SelectSelectorConfig=lambda **x:x,
                            SelectSelectorMode=SimpleNamespace(DROPDOWN="dropdown"))
        mods["homeassistant.helpers"].selector=sel
        mods["homeassistant.helpers"].entity_registry=SimpleNamespace(
            async_get=lambda hass: SimpleNamespace(async_get=lambda entity_id: None))
        mods["pem017.const"]=c;mods["pem017.engine"]=engine
        for name in ("notifications","notify_targets"):
            mods["pem017."+name]=load(name)
        self.patcher=patch.dict(sys.modules,mods);self.patcher.start();self.addCleanup(self.patcher.stop)
        self.f=module("config_flow")
        self.flow=self.f.ConfigFlow()
        self.states={
            "sensor.status":SimpleNamespace(state="idle",attributes={"options":["idle","running","finish","failed","offline"]}),
            "switch.printer":SimpleNamespace(state="on",attributes={}),
            "sensor.energy":SimpleNamespace(state="12.3",attributes={"unit_of_measurement":"kWh","state_class":"total_increasing"}),
        }
        self.flow.hass=SimpleNamespace(states=self.states,config=SimpleNamespace(currency="EUR",language="de"))
        self.f.notification_choices=lambda *args:[{"value":self.f.OFF,"label":"Off"}]

    async def start(self):
        return await self.flow.async_step_user({"name":"H2C","status_entity":"sensor.status","status_profile":"auto","switch_entity":"switch.printer"})

    async def test_wizard_normal_and_retry(self):
        self.states["switch.printer"].state="off"
        self.assertEqual((await self.start())["errors"]["switch_entity"],"switch_not_on")
        self.states["switch.printer"].state="on"
        self.assertEqual((await self.start())["step_id"],"energy")
        self.states["sensor.energy"].state="unavailable"
        self.assertEqual((await self.flow.async_step_energy({"energy_entity":"sensor.energy","price":.254,"precision":"3"}))["errors"]["energy_entity"],"sensor_unavailable")
        self.states["sensor.energy"].state="12.3"
        self.assertEqual((await self.flow.async_step_energy({"energy_entity":"sensor.energy","price":.254,"precision":"3"}))["step_id"],"details")
        self.assertEqual((await self.flow.async_step_details({}))["step_id"],"notifications")
        self.assertEqual((await self.flow.async_step_notifications({"notify_target":self.f.OFF}))["step_id"],"confirm")
        result=await self.flow.async_step_confirm({})
        self.assertTrue(result["created"])
        self.assertEqual(result["data"]["switch_entity"],"switch.printer")
        self.assertEqual(result["data"]["currency"],"EUR")

    async def test_unknown_enum_requires_mapping(self):
        self.states["sensor.status"].attributes["options"].append("working")
        self.assertEqual((await self.start())["step_id"],"mapping")
        result=await self.flow.async_step_mapping({**c.PRESETS,"active_states":"running,working"})
        self.assertEqual(result["step_id"],"energy")
        self.assertEqual(self.flow._pem_values["status_profile"],"custom")

    async def test_read_only_flow_source_and_automatic_options(self):
        opts=self.f.OptionsFlow()
        opts.hass=self.flow.hass
        opts.config_entry=SimpleNamespace(data={**c.DEFAULTS,"status_entity":"sensor.status"},options={})
        with self.assertRaises(AttributeError):
            opts.source = "would collide in Home Assistant"
        result=await opts.async_step_init({
            "price":.254,"precision":"3","status_profile":"auto",
            "switch_entity":"switch.printer","notify_target":self.f.OFF,
        })
        self.assertTrue(result["created"])
        self.assertEqual(result["data"]["switch_entity"], "switch.printer")
        self.assertEqual(result["data"]["status_profile"], "auto")
        self.assertEqual(opts.source,"user")

    async def test_options_preserve_manual_and_clear_switch(self):
        opts=self.f.OptionsFlow()
        opts.hass=self.flow.hass
        opts.config_entry=SimpleNamespace(data={**c.DEFAULTS,"status_entity":"sensor.status","switch_entity":"switch.printer","active_states":"running,working"},options={})
        inp={"price":.254,"precision":"3","status_profile":"custom","notify_target":self.f.OFF}
        self.assertEqual((await opts.async_step_init(inp))["step_id"],"mapping")
        result=await opts.async_step_mapping({**c.PRESETS,"active_states":"running,working"})
        self.assertEqual(result["data"]["switch_entity"],"")
        self.assertEqual(result["data"]["active_states"],"running,working")


class Translations(unittest.TestCase):
    def test_all_flow_steps_and_error_keys(self):
        en=json.loads((ROOT/"strings.json").read_text())
        def paths(d):
            return {k+"."+p for k,v in d.items() if isinstance(v,dict) for p in paths(v)} | {k for k,v in d.items() if not isinstance(v,dict)}
        for path in (ROOT/"translations").glob("*.json"):
            d=json.loads(path.read_text())
            self.assertEqual(paths(d),paths(en),path.name)
            for section in ("config","options"):
                for step in d[section]["step"].values():
                    self.assertNotIn("0.1.",step["description"])
