"""HA diagnostics: bounded, local, with allowlisted fields only."""
from copy import deepcopy

CATEGORIES = ("print", "standby", "off", "unknown")
FIELDS = ("kwh", "cost", "jobs", "completed_jobs", "incomplete_jobs", "aborted_jobs",
          "interrupted_jobs", "print", "standby", "off", "unknown",
          "print_cost", "standby_cost", "off_cost", "unknown_cost",
          "print_seconds", "standby_seconds", "off_seconds", "unknown_seconds",
          "operating_seconds", "observed_seconds", "standby_watts", "print_cost_hour",
          "paired_standby_seconds", "paired_standby_kwh", "paired_print_seconds", "paired_print_cost")


def totals(bucket):
    values = {key: bucket.get(key) for key in FIELDS}
    def residual(total, parts):
        if bucket.get(total) is None or any(bucket.get(p) is None for p in parts):
            return None
        return round(bucket[total] - sum(bucket[p] for p in parts), 9)
    values["checks"] = {
        "energy_balance_kwh": residual("kwh", CATEGORIES),
        "cost_balance": residual("cost", tuple(c + "_cost" for c in CATEGORIES)),
        "time_balance_seconds": residual("observed_seconds", tuple(c + "_seconds" for c in CATEGORIES)),
        "operating_balance_seconds": residual("operating_seconds", ("print_seconds", "standby_seconds")),
    }
    return values


def diagnostic_data(tracker):
    snap = tracker.snapshot
    job = snap.get("job")
    return {
        "integration_version": "1.0.0-rc.4", "schema": snap["schema"], "category": snap["category"],
        "meter_available": snap["meter_available"], "pending_restore": tracker.pending,
        "job_active": job is not None, "job_valid": job.get("valid") if job else None,
        "job_restored": bool(job and job.get("restored")),
        "meter_gaps": snap["meter_gaps"], "discarded_jobs": snap["discarded_jobs"],
        "complete_measurements": snap["lifetime"]["jobs"],
        "incomplete_jobs": snap["lifetime"]["incomplete_jobs"],
        "aborted_jobs": snap["lifetime"]["aborted_jobs"],
        "interrupted_jobs": snap["lifetime"]["interrupted_jobs"],
        "has_job_id": bool(tracker.config.get("job_id_entity")),
        "has_notification": bool(tracker.config.get("notify_action") or tracker.config.get("notify_entity")),
        "has_print_image": bool(tracker.config.get("image_entity")),
        "status_gap_pending": bool(snap.get("status_gap_pending")),
        "has_power": bool(tracker.config.get("power_entity")),
        "has_power_switch": bool(tracker.config.get("switch_entity")),
        "power_switch_state": tracker.read_switch() if hasattr(tracker, "read_switch") else "not_configured",
        "status_profile": tracker.config.get("status_profile", "legacy"),
        "dashboard_resource": getattr(tracker, "resource_status", "not_checked"),
        "offline_mapping": next((key for key in ("active_states", "finish_states", "idle_states", "failed_states", "off_states")
                                if "offline" in {s.strip().lower() for s in tracker.config.get(key, "").split(",")}), "unassigned"),
        "current_job": {key: job.get(key) for key in ("kwh", "cost", "seconds", "watts", "valid", "restored")} if job else None,
        "lifetime": totals(snap["lifetime"]),
        "current_periods": {p: totals(v["current"]) for p, v in snap["periods"].items()},
        # Only the engine's predefined events, no raw source identifiers, states, names or paths.
        "recent_events": deepcopy(tracker.meter.data.get("trace", [])),
    }


async def async_get_config_entry_diagnostics(hass, config_entry):
    return diagnostic_data(config_entry.runtime_data)


async def async_get_device_diagnostics(hass, config_entry, device):
    return diagnostic_data(config_entry.runtime_data)
