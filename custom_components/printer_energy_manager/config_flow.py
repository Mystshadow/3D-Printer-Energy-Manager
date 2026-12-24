"""Guided configuration; source validation and safe status presets."""
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.helpers import selector
from .const import (DOMAIN, DEFAULTS, PRESETS, STATUS_KEYS, UNASSIGNED,
                    entry_config, status_profile, classify_status, unmapped_states)
from .engine import parse_statuses, energy_kwh, power_w
from .notifications import valid_dashboard_path
from .notify_targets import OFF, selected_target, target_config, target_choices


def notification_choices(hass, config):
    services = hass.services.async_services().get("notify", {})
    entities = {s.entity_id: s.name for s in hass.states.async_all("notify")}
    return target_choices(services, entities, config, hass.config.language)


def field(key, values, required, control):
    marker = vol.Required if required else vol.Optional
    default = {"default": values[key]} if values.get(key) not in (None, "") else {}
    return {marker(key, **default): control}


def entity(key, values, required=False, domain="sensor", device_class=None):
    config = {"domain": domain}
    if device_class:
        config["device_class"] = device_class
    return field(key, values, required, selector.EntitySelector(selector.EntitySelectorConfig(**config)))


def dropdown(options, translation_key=None):
    config = dict(options=options, mode=selector.SelectSelectorMode.DROPDOWN)
    if translation_key:
        config["translation_key"] = translation_key
    return selector.SelectSelector(selector.SelectSelectorConfig(**config))


def profile_field(values):
    return field("status_profile", values, True, dropdown(["auto", "bambu", "custom"], "status_profile"))


def price_fields(values):
    return {
        vol.Required("price", default=values["price"]): vol.All(vol.Coerce(float), vol.Range(min=0, max=100)),
        vol.Required("precision", default=str(values["precision"])): dropdown(["2", "3"]),
    }


def suggested_job_id(hass, status_entity):
    """Offer the enabled Bambu Start Time sensor of the selected printer only."""
    from homeassistant.helpers import entity_registry as er
    registry = er.async_get(hass)
    status = registry.async_get(status_entity)
    if not status or status.platform != "bambu_lab" or not status.device_id:
        return ""
    candidates = [
        item.entity_id for item in er.async_entries_for_device(registry, status.device_id)
        if item.platform == "bambu_lab" and item.entity_id.startswith("sensor.")
        and item.disabled_by is None
        and (getattr(item, "translation_key", None) == "start_time"
             or item.unique_id.endswith("_start_time"))
        and getattr(item, "original_device_class", None) == "timestamp"
    ]
    return candidates[0] if len(candidates) == 1 else ""


def suggested_image(hass, status_entity):
    """Offer only a uniquely identified, enabled Bambu cover image on the same device."""
    from homeassistant.helpers import entity_registry as er
    registry = er.async_get(hass)
    status = registry.async_get(status_entity)
    if not status or status.platform != "bambu_lab" or not status.device_id:
        return ""
    candidates = [
        item.entity_id for item in er.async_entries_for_device(registry, status.device_id)
        if item.platform == "bambu_lab" and item.entity_id.startswith("image.")
        and item.disabled_by is None
        and (getattr(item, "translation_key", None) == "cover_image"
             or item.unique_id.endswith("_cover_image"))
    ]
    return candidates[0] if len(candidates) == 1 else ""


def info_fields(values):
    return {**entity("name_entity", values), **entity("remaining_entity", values), **entity("job_id_entity", values), **entity("image_entity", values, domain="image")}


def notification_fields(values, choices, selected):
    return {
        vol.Required("notify_target", default=selected): dropdown(choices),
        vol.Optional("notify_dashboard_path", default=values.get("notify_dashboard_path", "")): str,
    }


def status_fields(values):
    return {
        **{vol.Required(key, default=values[key]): str for key in STATUS_KEYS[:-1]},
        vol.Optional("off_states", default=values["off_states"]): str,
    }


def valid_statuses(data):
    groups = [parse_statuses(data.get(k, "")) for k in STATUS_KEYS]
    return (all(groups[:-1]) and sum(map(len, groups)) == len(set().union(*groups))
            and not (set().union(*groups) & {"unknown", "unavailable"}))


def apply_notification_choice(values, selection, choices):
    if selection not in {option["value"] for option in choices}:
        return "invalid_notify_action"
    try:
        values.update(target_config(selection))
    except ValueError:
        return "invalid_notify_action"
    if not valid_dashboard_path(values.get("notify_dashboard_path")):
        return "invalid_dashboard_path"
    return None


def state_info(hass, values):
    state = hass.states.get(values.get("status_entity", ""))
    options = state.attributes.get("options", []) if state else []
    options = options if isinstance(options, (list, tuple)) else []
    raw = state.state.strip().lower() if state else "unknown"
    if raw not in UNASSIGNED:
        options = [*options, raw]
    return raw, sorted({str(s) for s in options})


def validate_energy(hass, values):
    errors = {}
    energy = hass.states.get(values.get("energy_entity", ""))
    if not energy or energy_kwh(1, energy.attributes.get("unit_of_measurement")) is None:
        errors["energy_entity"] = "invalid_energy_unit"
    elif energy.attributes.get("state_class") not in ("total", "total_increasing"):
        errors["energy_entity"] = "not_cumulative"
    elif energy_kwh(energy.state, energy.attributes.get("unit_of_measurement")) is None:
        errors["energy_entity"] = "sensor_unavailable"
    if values.get("power_entity"):
        power = hass.states.get(values["power_entity"])
        if not power or power_w(1, power.attributes.get("unit_of_measurement")) is None:
            errors["power_entity"] = "invalid_power_unit"
        elif power_w(power.state, power.attributes.get("unit_of_measurement")) is None:
            errors["power_entity"] = "sensor_unavailable"
    return errors


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self):
        super().__init__()
        self._pem_values = {**DEFAULTS, "status_profile": "auto", "name": "3D Printer"}

    async def async_step_user(self, user_input=None):
        errors = {}
        v = self._pem_values
        if user_input is not None:
            v.update(user_input)
            v["switch_entity"] = user_input.get("switch_entity", "")
            if not v["name"].strip():
                errors["name"] = "empty_name"
            raw, options = state_info(self.hass, v)
            if raw in UNASSIGNED or raw == "off":
                errors["status_entity"] = "printer_unavailable"
            if v.get("switch_entity"):
                state = self.hass.states.get(v["switch_entity"])
                if not state or state.state != "on":
                    errors["switch_entity"] = "switch_not_on"
            if not errors:
                if v["status_profile"] != "custom":
                    v.update(PRESETS)
                    if unmapped_states(options, v):
                        return await self.async_step_mapping()
                    return await self.async_step_energy()
                return await self.async_step_mapping()
        return self.async_show_form(step_id="user", data_schema=vol.Schema({
            **field("name", v, True, str),
            **entity("status_entity", v, True, ["sensor", "binary_sensor", "input_select"]),
            **profile_field(v),
            **entity("switch_entity", v, domain="switch"),
        }), errors=errors)

    async def async_step_mapping(self, user_input=None):
        v = self._pem_values
        errors = {}
        raw, options = state_info(self.hass, v)
        if user_input is not None:
            v.update({k: user_input.get(k, "") for k in STATUS_KEYS})
            if not valid_statuses(v):
                errors["base"] = "invalid_states"
            elif classify_status(raw, v)[1] == "unknown":
                errors["base"] = "status_not_mapped"
            else:
                v["status_profile"] = "custom"
                return await self.async_step_energy()
        return self.async_show_form(step_id="mapping", data_schema=vol.Schema(status_fields(v)),
            description_placeholders={"current": raw, "states": ", ".join(options) or "—",
                                      "unmapped": ", ".join(unmapped_states(options, v)) or "—"},
            errors=errors)

    async def async_step_energy(self, user_input=None):
        v = self._pem_values
        errors = {}
        if user_input is not None:
            v.update(user_input)
            v["power_entity"] = user_input.get("power_entity", "")
            errors = validate_energy(self.hass, v)
            if not errors:
                await self.async_set_unique_id(v["energy_entity"])
                self._abort_if_unique_id_configured()
                return await self.async_step_details()
        return self.async_show_form(step_id="energy", data_schema=vol.Schema({
            **entity("energy_entity", v, True, device_class="energy"),
            **entity("power_entity", v, device_class="power"), **price_fields(v),
        }), errors=errors)

    async def async_step_details(self, user_input=None):
        v = self._pem_values
        if user_input is not None:
            v.update({k: user_input.get(k, "") for k in ("name_entity", "remaining_entity", "job_id_entity", "image_entity")})
            return await self.async_step_notifications()
        # Suggest, never enforce; the normal optional selector can be cleared.
        defaults = {**v}
        if not defaults.get("job_id_entity"):
            defaults["job_id_entity"] = suggested_job_id(self.hass, v["status_entity"])
        if not defaults.get("image_entity"):
            defaults["image_entity"] = suggested_image(self.hass, v["status_entity"])
        return self.async_show_form(step_id="details", data_schema=vol.Schema(info_fields(defaults)))

    async def async_step_notifications(self, user_input=None):
        v = self._pem_values
        choices = notification_choices(self.hass, v)
        selected = selected_target(v)
        errors = {}
        if user_input is not None:
            selected = user_input["notify_target"]
            v["notify_dashboard_path"] = user_input.get("notify_dashboard_path", "")
            if (error := apply_notification_choice(v, selected, choices)):
                errors["base"] = error
            else:
                return await self.async_step_confirm()
        return self.async_show_form(step_id="notifications", data_schema=vol.Schema(
            notification_fields(v, choices, selected if selected in {o["value"] for o in choices} else OFF)),
            errors=errors)

    async def async_step_confirm(self, user_input=None):
        v = self._pem_values
        raw, options = state_info(self.hass, v)
        category = classify_status(raw, v)[1]
        errors = {}
        # Recheck required live inputs: confirmation is also a retry.
        if raw in UNASSIGNED or category in ("unknown", "off"):
            errors["base"] = "printer_unavailable"
        elif validate_energy(self.hass, v):
            errors["base"] = "sensor_unavailable"
        elif v.get("switch_entity") and (
                (switch := self.hass.states.get(v["switch_entity"])) is None or switch.state != "on"):
            errors["base"] = "switch_not_on"
        if user_input is not None and not errors:
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=v["name"].strip(), data={**v, "currency": self.hass.config.currency})
        return self.async_show_form(step_id="confirm", data_schema=vol.Schema({}), errors=errors,
            description_placeholders={"name": v["name"], "status": raw, "energy": v["energy_entity"],
                                      "power": v.get("power_entity") or "—", "switch": v.get("switch_entity") or "—",
                                      "job": v.get("job_id_entity") or "—"})

    @staticmethod
    def async_get_options_flow(config_entry):
        return OptionsFlow()


class OptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        saved = entry_config(self.config_entry)
        v = {**saved, **(user_input or {})}
        v["status_profile"] = user_input["status_profile"] if user_input else status_profile(saved)
        choices = notification_choices(self.hass, saved)
        valid_choices = {o["value"] for o in choices}
        selected = user_input["notify_target"] if user_input else selected_target(saved)
        errors = {}
        if user_input is not None:
            for key in ("name_entity", "remaining_entity", "job_id_entity", "image_entity", "switch_entity", "notify_dashboard_path"):
                v[key] = user_input.get(key, "")
            if (error := apply_notification_choice(v, selected, choices)):
                errors["base"] = error
            else:
                self._pem_values = {k: v[k] for k in ("price", "precision", "name_entity", "remaining_entity", "job_id_entity", "image_entity",
                    "switch_entity", "notify_dashboard_path", "notify_action", "notify_entity", "status_profile", *STATUS_KEYS)}
                self._pem_source_config = v
                if v["status_profile"] != "custom":
                    self._pem_values.update(PRESETS)
                    raw, options = state_info(self.hass, v)
                    if not unmapped_states(options, self._pem_values):
                        return self.async_create_entry(title="", data=self._pem_values)
                return await self.async_step_mapping()
        return self.async_show_form(step_id="init", data_schema=vol.Schema({
            **price_fields(v), **entity("switch_entity", v, domain="switch"), **profile_field(v),
            **info_fields(v), **notification_fields(v, choices, selected if selected in valid_choices else OFF),
        }), errors=errors)

    async def async_step_mapping(self, user_input=None):
        v = self._pem_values
        errors = {}
        raw, options = state_info(self.hass, self._pem_source_config)
        if user_input is not None:
            v.update({k: user_input.get(k, "") for k in STATUS_KEYS})
            if not valid_statuses(v):
                errors["base"] = "invalid_states"
            elif raw not in UNASSIGNED and classify_status(raw, v)[1] == "unknown":
                errors["base"] = "status_not_mapped"
            else:
                v["status_profile"] = "custom"
                return self.async_create_entry(title="", data=v)
        return self.async_show_form(step_id="mapping", data_schema=vol.Schema(status_fields(v)),
            description_placeholders={"current": raw, "states": ", ".join(options) or "—",
                                      "unmapped": ", ".join(unmapped_states(options, v)) or "—"}, errors=errors)
