DOMAIN = "printer_energy_manager"
DEFAULTS = {
    "price": 0.254,
    "switch_entity": "",
    "precision": "3",
    "name_entity": "",
    "image_entity": "",
    "remaining_entity": "",
    "notify_action": "",
    "notify_entity": "",
    "notify_dashboard_path": "",
    "active_states": "prepare,init,slicing,running,printing,pause,paused",
    "finish_states": "finish,finished,complete,completed",
    "idle_states": "idle,ready,standby",
    "off_states": "off",
    "job_id_entity": "",
    "failed_states": "failed,error,cancelled,canceled,aborted",
}

def entry_config(entry):
    config = {**DEFAULTS, **entry.data, **entry.options}
    if "off_states" not in entry.data and "off_states" not in entry.options:
        config["idle_states"] = ",".join(s.strip() for s in config["idle_states"].split(",") if s.strip().lower() != "off")
    # Migrate only the former built-in defaults, not user-defined mappings.
    if {s.strip().lower() for s in config["idle_states"].split(",")} == {"idle", "ready", "standby", "offline"}:
        config["idle_states"] = DEFAULTS["idle_states"]
    return config

VERSION = "1.0.0-rc.3"
STATUS_KEYS = ("active_states", "finish_states", "idle_states", "failed_states", "off_states")
PRESETS = {key: DEFAULTS[key] for key in STATUS_KEYS}
UNASSIGNED = {"unknown", "unavailable", "offline", "none", ""}


def status_profile(config):
    """Preserve existing deliberate mappings, including after updates."""
    return config.get("status_profile") or (
        "auto" if all(config.get(k) == PRESETS[k] for k in STATUS_KEYS) else "custom")


def classify_status(raw, config, switch="not_configured"):
    """Read-only power switch is authoritative when explicitly off."""
    raw = str(raw or "unknown").strip().lower()
    if switch == "off":
        return "off", "off", "off"
    if switch != "not_configured" and raw == "offline":
        return raw, "unknown", None
    for key, category, terminal in [
        ("active_states", "print", None), ("finish_states", "standby", "finish"),
        ("off_states", "off", "off"), ("idle_states", "standby", "idle"),
        ("failed_states", "standby", "failed"),
    ]:
        if raw not in ("unknown", "unavailable") and raw in {
            s.strip().lower() for s in config.get(key, "").split(",") if s.strip()
        }:
            return raw, category, terminal
    return raw, "unknown", None


def unmapped_states(options, config):
    return sorted({str(s).strip().lower() for s in options}
                  - UNASSIGNED - {s.strip().lower() for key in STATUS_KEYS
                                  for s in config.get(key, "").split(",")})
