"""Energy and status entities; dashboard data is local to Home Assistant."""
from homeassistant.components.sensor import SensorEntity, SensorDeviceClass, SensorStateClass
from homeassistant.helpers.device_registry import DeviceInfo
from .const import DOMAIN

# key, friendly name, units, device class, state class, icon
SPECS = [
    ("summary", "Energy overview", None, None, None, "mdi:printer-3d"),
    ("power", "Power", "W", SensorDeviceClass.POWER, SensorStateClass.MEASUREMENT, "mdi:flash"),
    ("lifetime_kwh", "Tracked energy", "kWh", SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING, "mdi:lightning-bolt"),
    ("lifetime_cost", "Tracked cost", "currency", SensorDeviceClass.MONETARY, SensorStateClass.TOTAL, "mdi:cash"),
    ("lifetime_standby", "Tracked standby energy", "kWh", SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING, "mdi:sleep"),
    ("lifetime_standby_cost", "Tracked standby cost", "currency", SensorDeviceClass.MONETARY, SensorStateClass.TOTAL, "mdi:cash"),
    ("lifetime_print", "Tracked printing energy", "kWh", SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING, "mdi:printer-3d"),
    ("lifetime_unknown", "Tracked unassigned energy", "kWh", SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING, "mdi:help-circle-outline"),
    ("meter_total", "Source meter total", "kWh", SensorDeviceClass.ENERGY, None, "mdi:counter"),
    ("job_kwh", "Current print energy", "kWh", SensorDeviceClass.ENERGY, None, "mdi:lightning-bolt"),
    ("job_cost", "Current print cost", "currency", SensorDeviceClass.MONETARY, None, "mdi:cash"),
    ("last_kwh", "Last print energy", "kWh", SensorDeviceClass.ENERGY, None, "mdi:lightning-bolt"),
    ("last_cost", "Last print cost", "currency", SensorDeviceClass.MONETARY, None, "mdi:cash"),
    ("last_watts", "Last print average power", "W", SensorDeviceClass.POWER, None, "mdi:flash"),
    ("last_seconds", "Last print duration", "s", SensorDeviceClass.DURATION, None, "mdi:clock-outline"),
]
for period in ("day", "week", "month", "year"):
    SPECS.extend([
        (f"{period}_kwh", f"{period.title()} energy", "kWh", SensorDeviceClass.ENERGY, None, "mdi:calendar"),
        (f"{period}_cost", f"{period.title()} cost", "currency", SensorDeviceClass.MONETARY, None, "mdi:cash"),
        (f"{period}_standby", f"{period.title()} standby energy", "kWh", SensorDeviceClass.ENERGY, None, "mdi:sleep"),
        (f"{period}_print", f"{period.title()} printing energy", "kWh", SensorDeviceClass.ENERGY, None, "mdi:printer-3d"),
        (f"{period}_jobs", f"{period.title()} completed prints", None, None, None, "mdi:counter"),
        (f"{period}_avg_kwh", f"{period.title()} average print energy", "kWh", SensorDeviceClass.ENERGY, None, "mdi:chart-line"),
        (f"{period}_avg_cost", f"{period.title()} average print cost", "currency", SensorDeviceClass.MONETARY, None, "mdi:cash"),
    ])

# New IDs are additive; never rename existing keys.
SPECS.extend([
    ("job_seconds", "Current print duration", "s", SensorDeviceClass.DURATION, None, "mdi:clock-outline"),
    ("job_watts", "Current print average power", "W", SensorDeviceClass.POWER, None, "mdi:flash"),
    ("job_cost_hour", "Current print cost per hour", "currency/hour", None, None, "mdi:cash-clock"),
    ("job_predicted_kwh", "Estimated total print energy", "kWh", SensorDeviceClass.ENERGY, None, "mdi:chart-line"),
    ("job_predicted_cost", "Estimated total print cost", "currency", SensorDeviceClass.MONETARY, None, "mdi:chart-line"),
    ("job_remaining_seconds", "Current print remaining time", "s", SensorDeviceClass.DURATION, None, "mdi:timer-sand"),
    ("job_name", "Current print name", None, None, None, "mdi:file-outline"),
    ("last_name", "Last print name", None, None, None, "mdi:file-outline"),
])
for period in ("day", "week", "month", "year", "lifetime"):
    for field, name, unit, dc, icon in [
        ("print_seconds", "printing duration", "s", SensorDeviceClass.DURATION, "mdi:clock-outline"),
        ("operating_seconds", "total operating duration", "s", SensorDeviceClass.DURATION, "mdi:clock-check-outline"),
        ("observed_seconds", "total observed duration", "s", SensorDeviceClass.DURATION, "mdi:clock-outline"),
        ("standby_seconds", "standby duration", "s", SensorDeviceClass.DURATION, "mdi:sleep"),
        ("unknown_seconds", "unassigned duration", "s", SensorDeviceClass.DURATION, "mdi:clock-alert-outline"),
        ("standby_watts", "average standby power", "W", SensorDeviceClass.POWER, "mdi:flash"),
        ("print_cost_hour", "printing cost per hour", "currency/hour", None, "mdi:cash-clock"),
    ]:
        SPECS.append((f"{period}_{field}", f"{period.title()} {name}", unit, dc, None, icon))

for period in ("day", "week", "month", "year", "lifetime"):
    for field, name, unit, dc in [
        ("off", "off energy", "kWh", SensorDeviceClass.ENERGY),
        ("off_cost", "off cost", "currency", SensorDeviceClass.MONETARY),
        ("off_seconds", "off duration", "s", SensorDeviceClass.DURATION),
        ("completed_jobs", "observed completed prints", None, None),
        ("incomplete_jobs", "incomplete print measurements", None, None),
        ("aborted_jobs", "aborted prints", None, None),
        ("interrupted_jobs", "unconfirmed print outcome", None, None),
    ]:
        SPECS.append((f"{period}_{field}", f"{period.title()} {name}", unit, dc, None, "mdi:counter"))

async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([PrinterSensor(entry.runtime_data, spec) for spec in SPECS
                        if (spec[0] != "power" or entry.data.get("power_entity"))
                        and (spec[0] not in ("job_name", "last_name") or entry.runtime_data.config.get("name_entity"))
                        and (spec[0] not in ("job_remaining_seconds", "job_predicted_cost", "job_predicted_kwh") or entry.runtime_data.config.get("remaining_entity"))])

class PrinterSensor(SensorEntity):
    _attr_should_poll = False
    _attr_has_entity_name = True
    # Keep large arrays out of recorder; the integration stores its own history.
    _unrecorded_attributes = frozenset({"history", "daily", "monthly", "power_hours", "periods", "lifetime", "job", "last", "other_history", "last_outcome", "image_entity"})

    def __init__(self, tracker, spec):
        self.tracker = tracker
        self.key, name, unit, dc, sc, icon = spec
        self._attr_unique_id = f"{tracker.entry.entry_id}_{self.key}"
        self._attr_translation_key = self.key
        self.currency = tracker.config.get("currency", tracker.hass.config.currency)
        self._attr_native_unit_of_measurement = self.currency if unit == "currency" else (self.currency + "/h" if unit == "currency/hour" else unit)
        self._attr_device_class, self._attr_state_class, self._attr_icon = dc, sc, icon
        if unit in ("currency", "currency/hour", "kWh"):
            self._attr_suggested_display_precision = int(tracker.config["precision"])
        elif unit == "W":
            self._attr_suggested_display_precision = 1
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, tracker.entry.entry_id)},
                                           name=tracker.entry.title, manufacturer="3D Printer Energy Manager")

    @property
    def native_value(self):
        snap = self.tracker.snapshot
        if self.key == "summary":
            return snap["status"]
        if self.key == "power":
            return snap["power"]
        if self.key == "meter_total":
            return self.tracker.read_energy()
        group, field = self.key.split("_", 1)
        if group in ("job", "last", "lifetime"):
            bucket = snap[group]
            if not bucket or (group == "job" and field not in ("name", "remaining_seconds") and (not bucket["valid"] or not snap["meter_available"] or snap["category"] != "print")):
                return None
        else:
            bucket = snap["periods"][group]["current"]
        if field.startswith("avg_"):
            val = bucket["job_" + field[4:]] / bucket["jobs"] if bucket["jobs"] else None
        else:
            val = bucket.get(field)
        return round(val, 9) if isinstance(val, float) else val

    @property
    def extra_state_attributes(self):
        if self.key == "summary":
            return {**self.tracker.snapshot, "printer_name": self.tracker.entry.title,
                    "pem_summary": True, "currency": self.currency,
                    "image_entity": self.tracker.config.get("image_entity") or None,
                    "price": self.tracker.rate, "source_meter": self.tracker.read_energy(),
                    "precision": int(self.tracker.config["precision"]),
                    "status_kind": self.tracker.read_status()[2] or self.tracker.snapshot["category"]}
        return None

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        self.async_on_remove(self.tracker.subscribe(self.async_write_ha_state))
