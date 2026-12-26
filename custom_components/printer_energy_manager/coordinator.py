"""Event-driven HA adapter. No polling of printer or meter."""
import logging
from copy import deepcopy
from datetime import datetime
from homeassistant.core import callback
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
from .const import DOMAIN, entry_config, classify_status
from .engine import (Meter, energy_kwh, power_w, remaining_seconds,
                     IDENTITY_STABLE, STATUS_GAP_LIMIT, TRANSIENT_STATES, RUNNING_STATES)

_LOGGER = logging.getLogger(__name__)

class Tracker:
    def __init__(self, hass, entry):
        self.hass, self.entry = hass, entry
        self.config = entry_config(entry)
        self.store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self.listeners = set()
        self.unsubs = []
        self.rate = float(self.config["price"])
        self._await_status_after_on = False
        self._status_gap = None
        self._gap_timer = None

    def read_energy(self):
        s = self.hass.states.get(self.config["energy_entity"])
        return energy_kwh(s.state, s.attributes.get("unit_of_measurement")) if s else None

    def read_power(self):
        entity = self.config.get("power_entity")
        s = self.hass.states.get(entity) if entity else None
        return power_w(s.state, s.attributes.get("unit_of_measurement")) if s else None

    def read_switch(self):
        entity = self.config.get("switch_entity")
        if not entity:
            return "not_configured"
        state = self.hass.states.get(entity)
        return state.state if state and state.state in ("on", "off") else "unavailable"

    def read_status(self):
        s = self.hass.states.get(self.config["status_entity"])
        switch = self.read_switch()
        if switch == "on" and getattr(self, "_await_status_after_on", False):
            return "unknown", "unknown", None
        return classify_status(s.state if s else "unknown", self.config, switch)

    def read_metadata(self):
        name_id = self.config.get("name_entity")
        remaining_id = self.config.get("remaining_entity")
        name = self.hass.states.get(name_id) if name_id else None
        remaining = self.hass.states.get(remaining_id) if remaining_id else None
        label = name.state.strip() if name else ""
        if label.lower() in {"unknown", "unavailable", "none"}:
            label = ""
        return label, remaining_seconds(remaining.state, remaining.attributes.get("unit_of_measurement")) if remaining else None

    def read_identity(self):
        entity = self.config.get("job_id_entity")
        state = self.hass.states.get(entity) if entity else None
        value = state.state.strip() if state else ""
        self._identity_changed_at = getattr(state, "last_changed", None)
        return entity + ":" + value if value and value.lower() not in {"unknown", "unavailable", "none"} else None

    def _check_minute(self, identity, now):
        if identity:
            self.meter.bind_fresh_minute(identity, getattr(self, "_identity_changed_at", None), now)

    def try_resume(self, now):
        energy = self.read_energy()
        raw, category, terminal = self.read_status()
        identity = self.read_identity()
        if (now.timestamp() - self.pending_since < 300
                and (energy is None or category == "unknown"
                     or (category == "print" and self.config.get("job_id_entity") and not identity))):
            if not getattr(self, "_restore_wait_logged", False):
                self.meter.trace(now, "restore_wait", meter_available=energy is not None,
                                 status_known=category != "unknown", identity_available=bool(identity))
                self._restore_wait_logged = True
            return False
        self.pending = False
        self.meter.resume(energy, raw, category, terminal, now, self.rate, identity)
        return True

    async def start(self):
        self.meter = Meter(await self.store.async_load())
        now = dt_util.now()
        job = self.meter.data["job"]
        self.pending = bool(job and job.get("valid") and job.get("job_id"))
        self.pending_since = now.timestamp()
        if self.pending:
            self.try_resume(now)
        else:
            self.meter.resume(self.read_energy(), *self.read_status(), now, self.rate, self.read_identity())
        self.publish(now)
        entities = [self.config["energy_entity"], self.config["status_entity"]]
        entities += [self.config[k] for k in ("power_entity", "name_entity", "remaining_entity", "job_id_entity", "switch_entity") if self.config.get(k)]
        self.unsubs = [
            async_track_state_change_event(self.hass, list(set(entities)), self.changed),
            async_track_time_change(self.hass, self.tick, second=[0, 30]),
        ]
        self.persist()

    @callback
    def persist(self):
        if not self.pending:
            self.store.async_delay_save(lambda: self.meter.data, 5)

    def _end_status_gap(self, now, reason, recover=False):
        gap = getattr(self, "_status_gap", None)
        if not gap:
            return
        if recover:
            self.meter = gap["candidate"]
            self.meter.data["job"]["bridged"] = True
        timer = getattr(self, "_gap_timer", None)
        if timer is not None:
            timer.cancel()
        self._gap_timer = None
        self._status_gap = None
        self.meter.trace(now, "status_gap_resolved", decision="bridged" if recover else "rejected",
                         reason=reason, seconds=round(now.timestamp() - gap["at"].timestamp(), 3))

    @callback
    def _expire_status_gap(self):
        now = dt_util.now()
        self._end_status_gap(now, "timeout")
        self.persist()
        self.publish(now)

    def _process_status_gap(self, now, raw, category, identity, entity):
        """Keep a bounded speculative copy; persist only conservative accounting.

        Publish the last committed totals until a same-ID running status returns.
        Never decrease a published cumulative category sensor when resolving a gap.
        Restart, missing ID, power-off, reset, or unavailable meter reject recovery.
        """
        gap = getattr(self, "_status_gap", None)
        source = self.config["status_entity"]
        if gap:
            candidate = gap["candidate"]
            energy = self.read_energy()
            elapsed = now.timestamp() - gap["at"].timestamp()
            same_name = True
            if gap["name"]:
                name, _ = self.read_metadata()
                same_name = not name or name == gap["name"]
            if not 0 <= elapsed <= STATUS_GAP_LIMIT:
                reason = "timeout"
            elif self.read_switch() != "on":
                reason = "switch_not_on"
            elif identity != gap["identity"] or not same_name:
                reason = "identity_unverified"
            elif energy is None or energy < candidate.data["baseline"]:
                reason = "meter_unverified"
            elif not ((category == "unknown" and raw in TRANSIENT_STATES)
                      or (category == "print" and raw in RUNNING_STATES)):
                reason = "status_changed"
            else:
                if entity == source and category == "print":
                    self._end_status_gap(now, "same_running_job", recover=True)
                    return
                if entity in (self.config["energy_entity"], source, self.config.get("switch_entity")):
                    candidate.meter(energy, now, self.rate)
                candidate.advance(now)
                candidate.record_power(self.read_power(), now)
                candidate.metadata(*self.read_metadata())
                return
            self._end_status_gap(now, reason)
            return
        job = self.meter.data["job"]
        if not (entity == source and category == "unknown" and raw in TRANSIENT_STATES
                and self.meter.data["category"] == "print" and self.meter.data["status"] in RUNNING_STATES
                and job and job["valid"] and identity and job.get("job_id") == identity
                and self.config.get("switch_entity") and self.read_switch() == "on"
                and not self.meter.gap and self.meter.meter_available):
            return
        seen = job.get("identity_seen")
        if not seen or now.timestamp() - datetime.fromisoformat(seen).timestamp() < IDENTITY_STABLE:
            return
        value = self.read_energy()
        if value is None or self.meter.data["baseline"] is None or value < self.meter.data["baseline"]:
            return
        # The boundary sample belongs to the previously observed running state.
        self.meter.meter(value, now, self.rate)
        self.meter.trace(now, "status_gap_started", status=raw)
        candidate = deepcopy(self.meter)
        candidate.data["job"]["startup_closed"] = True
        self._status_gap = {"at": now, "identity": identity, "name": job.get("name"),
                            "candidate": candidate, "committed": self.meter.snapshot(now, self.rate)}
        self._gap_timer = self.hass.loop.call_later(STATUS_GAP_LIMIT, self._expire_status_gap)

    @callback
    def changed(self, event):
        e = event.data["entity_id"]
        old, new = event.data.get("old_state"), event.data.get("new_state")
        # Do not start a phantom print from stale cached status upon re-powering.
        # Wait for the next observed status report after an explicit off -> on.
        awaiting = getattr(self, "_await_status_after_on", False)
        if e == self.config.get("switch_entity") and new is not None:
            if new.state == "off":
                self._await_status_after_on = False
            elif new.state == "on" and old is not None and old.state == "off":
                status = self.hass.states.get(self.config["status_entity"])
                self._await_status_after_on = not (
                    status and status.last_updated >= new.last_changed)
        if e == self.config["status_entity"] and awaiting:
            self._await_status_after_on = False
        if not (e == self.config["status_entity"] and awaiting) and old is not None and new is not None and old.state == new.state and old.attributes.get("unit_of_measurement") == new.attributes.get("unit_of_measurement"):
            return
        now = dt_util.now()
        if e == self.config.get("switch_entity"):
            self.meter.trace(now, "power_switch", state=self.read_switch())
        if self.pending:
            self.try_resume(now)
            self.persist()
            self.publish(now)
            return
        identity = self.read_identity()
        job = self.meter.data["job"]
        raw, category, terminal = self.read_status()
        self._process_status_gap(now, raw, category, identity, e)
        if e == self.config.get("job_id_entity"):
            self.meter.trace(now, "identity_signal", present=bool(identity), category=category,
                             matches_active=bool(job and identity and job.get("job_id") == identity))
        if category == "print":
            self._check_minute(identity, now)
        if category == "print" and self.meter.identity_action(identity, now, raw) == "split":
            self.meter.gap = self.meter.data["gap"] = True
            self.meter.meter(self.read_energy(), now, self.rate, gap_reason="identity_changed")
            self.meter.identity(identity, now, raw)
        if e == self.config["energy_entity"]:
            self.meter.meter(self.read_energy(), now, self.rate)
        elif e in (self.config["status_entity"], self.config.get("switch_entity")):
            split = category != "print" and self.meter.identity_action(identity, now, raw) == "split"
            if split:
                self.meter.gap = self.meter.data["gap"] = True
            self.meter.meter(self.read_energy(), now, self.rate, gap_reason="identity_changed" if split else "meter_gap")
            old_last = self.meter.data["last"]
            self.meter.status(raw, category, terminal, now, identity)
            if category == "print":
                self._check_minute(identity, now)
            if self.meter.data["last"] is not old_last and self.meter.data["last"] is not None:
                if self.config.get("notify_action") or self.config.get("notify_entity"):
                    self.hass.async_create_task(self.notify(dict(self.meter.data["last"])))
        elif e == self.config.get("job_id_entity"):
            self.meter.identity(identity, now, raw)
        elif e == self.config.get("power_entity"):
            self.meter.record_power(self.read_power(), now)
        if category == "print" and e != self.config["status_entity"] and e != self.config.get("job_id_entity"):
            self.meter.identity(identity, now, raw)
        self.persist()
        self.publish(now)

    @callback
    def tick(self, now):
        # Local cached state only; no requests to the meter or printer.
        now = dt_util.now()
        if self.pending:
            self.try_resume(now)
            self.persist()
            self.publish(now)
            return
        if getattr(self, "_status_gap", None):
            raw, category, _ = self.read_status()
            self._process_status_gap(now, raw, category, self.read_identity(), None)
        elif self.meter.data["job"] and self.meter.data["category"] == "print":
            raw, category, _ = self.read_status()
            if category == "print":
                identity = self.read_identity()
                self._check_minute(identity, now)
                if self.meter.identity_action(identity, now, raw) == "split":
                    self.meter.gap = self.meter.data["gap"] = True
                    self.meter.meter(self.read_energy(), now, self.rate, gap_reason="identity_changed")
                self.meter.identity(identity, now, raw)
        elif now.minute % 5 or now.second:
            return
        self.meter.advance(now)
        if now.minute == 0 and now.second == 0:
            self.meter.record_power(self.read_power(), now)
        self.persist()
        self.publish(now)

    @callback
    def publish(self, now):
        meter = self.meter
        if self.pending:
            meter = Meter(self.meter.data)
            meter.data["status"] = "unknown"
            meter.data["category"] = "unknown"
            meter._invalidate()
        meter.metadata(*self.read_metadata())
        meter.record_power(self.read_power(), now)
        live = meter.snapshot(now, self.rate)
        gap = getattr(self, "_status_gap", None)
        if gap:
            self.snapshot = {**gap["committed"], "status": live["status"],
                             "category": live["category"], "job": live["job"],
                             "power": live["power"], "meter_available": live["meter_available"],
                             "status_gap_pending": True}
            # Do not expose provisional job totals as reliable.
        else:
            self.snapshot = live
        for listener in list(self.listeners):
            listener()

    @callback
    def subscribe(self, listener):
        self.listeners.add(listener)
        return lambda: self.listeners.discard(listener)

    async def notify(self, job, test=False):
        """Optional, no dependency; failures cannot interrupt accounting."""
        try:
            from .notifications import notification_payload
            call = notification_payload(self.entry.title, job, self.config,
                self.hass.config.currency, getattr(self.hass.config, "language", "en"), test=test)
            if call:
                service, payload = call
                await self.hass.services.async_call("notify", service, payload, blocking=True)
                self.meter.trace(dt_util.now(), "notification", test=test, result="sent")
                self.persist()
                return True
            self.meter.trace(dt_util.now(), "notification", test=test, result="not_configured")
            self.persist()
            return False
        except Exception:
            self.meter.trace(dt_util.now(), "notification", test=test, result="failed")
            self.persist()
            _LOGGER.exception("Printer Energy Manager: notification could not be sent")
            return False

    async def stop(self):
        for remove in self.unsubs:
            remove()
        self.unsubs.clear()
        if not self.pending:
            now = dt_util.now()
            self._end_status_gap(now, "tracker_stopped")
            self.meter.advance(now)
        self.meter.trace(dt_util.now(), "tracker_stopped", pending_restore=self.pending)
        await self.store.async_save(self.meter.data)
