"""Pure, serializable energy accounting; no Home Assistant dependencies."""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, time
from math import isfinite

CATEGORIES = ("print", "standby", "off", "unknown")
PERIODS = ("day", "week", "month", "year")
TRACE_LIMIT = 250
# Only an explicitly observed new job can reconcile provisional IDs.
IDENTITY_GRACE = 60
IDENTITY_STABLE = 15
STATUS_GAP_LIMIT = 120
TRANSIENT_STATES = {"offline", "unknown", "unavailable"}
PREPARATION_STATES = {"prepare", "init", "slicing"}
RUNNING_STATES = {"running", "printing"}
STARTUP_STATES = PREPARATION_STATES | RUNNING_STATES


def number(value):
    try:
        n = float(value)
        return n if isfinite(n) and n >= 0 else None
    except (ValueError, TypeError):
        return None


def energy_kwh(value, unit):
    n = number(value)
    factor = {"wh": .001, "kwh": 1, "mwh": 1000}.get(str(unit).lower())
    return n * factor if n is not None and factor is not None else None


def power_w(value, unit):
    n = number(value)
    factor = {"W": 1, "kW": 1000, "mW": .001, "MW": 1000000}.get(str(unit))
    return n * factor if n is not None and factor is not None else None


def remaining_seconds(value, unit):
    """Only explicit units; never infer hours/minutes from magnitude."""
    n = number(value)
    factor = {"s": 1, "min": 60, "h": 3600, "d": 86400,
              "ms": .001}.get(str(unit).strip().lower())
    result = n * factor if n is not None and factor is not None else None
    return result if result is not None and isfinite(result) else None


def time_metrics(bucket):
    result = deepcopy(bucket)
    for field in ("off", "off_cost", "incomplete_jobs", "aborted_jobs", "interrupted_jobs"):
        result.setdefault(field, 0)
    result["completed_jobs"] = result["jobs"] + result["incomplete_jobs"]
    for category in CATEGORIES:
        result[category + "_seconds"] = bucket.get(category + "_seconds") if bucket.get("observed_seconds", 0) > 0 else None
    result["operating_seconds"] = (bucket.get("print_seconds", 0) + bucket.get("standby_seconds", 0)
                                   if bucket.get("observed_seconds", 0) > 0 else None)
    result["observed_seconds"] = bucket.get("observed_seconds") or None
    for category, field, energy, scale in (
        ("standby", "standby_watts", "kwh", 3600000),
        ("print", "print_cost_hour", "cost", 3600),
    ):
        seconds = bucket.get("paired_" + category + "_seconds", 0)
        result[field] = bucket.get("paired_" + category + "_" + energy, 0) * scale / seconds if seconds > 0 else None
    return result


def empty():
    return {"kwh": 0.0, "cost": 0.0, "print": 0.0, "standby": 0.0,
            "unknown": 0.0, "print_cost": 0.0, "standby_cost": 0.0,
            "unknown_cost": 0.0, "jobs": 0, "job_kwh": 0.0, "job_cost": 0.0}


def keys(now):
    d = now.date()
    return {"day": d.isoformat(), "week": (d - timedelta(days=d.weekday())).isoformat(),
            "month": d.strftime("%Y-%m"), "year": str(d.year)}


def prior(now):
    d = now.date()
    return {"day": (d - timedelta(days=1)).isoformat(),
            "week": (d - timedelta(days=d.weekday()+7)).isoformat(),
            "month": (d.replace(day=1) - timedelta(days=1)).strftime("%Y-%m"),
            "year": str(d.year-1)}


def add(bucket, delta, cost, category):
    bucket["kwh"] += delta
    bucket["cost"] += cost
    bucket[category] = bucket.get(category, 0) + delta
    bucket[category + "_cost"] = bucket.get(category + "_cost", 0) + cost


def add_job(bucket, job):
    bucket["jobs"] += 1
    bucket["job_kwh"] += job["kwh"]
    bucket["job_cost"] += job["cost"]


def parse_statuses(value):
    return {s.strip().lower() for s in str(value).split(",") if s.strip()}


class Meter:
    """Track cumulative meter differences and completed jobs, conservatively."""
    def __init__(self, saved=None):
        self.data = deepcopy(saved) if saved else {
            "started": None, "baseline": None, "status": "unknown",
            "category": "unknown", "job": None, "last": None,
            "history": [], "lifetime": empty(), "buckets": {p: {} for p in PERIODS},
            "meter_gaps": 0, "discarded_jobs": 0,
        }
        self.data.setdefault("power_hours", {})
        self.data.setdefault("other_history", [])
        self.data.setdefault("last_outcome", None)
        self.data.setdefault("trace", [])
        self.gap = self.data.get("gap", False)
        self.power = None
        self.clock = None
        self.energy_clock = None
        self.remaining = None
        self.data.setdefault("time_started", None)
        self.meter_available = False

    def trace(self, now, event, **details):
        """Keep bounded diagnostic events; callers pass only sanitized fields."""
        self.data["trace"].append({"at": now.isoformat(), "event": event, **details})
        del self.data["trace"][:-TRACE_LIMIT]

    def _timestamp_identity(self, identity):
        if not identity:
            return None
        try:
            dt = datetime.fromisoformat(identity.partition(":")[2])
            return dt.timestamp() if dt.tzinfo is not None else None
        except (ValueError, OverflowError):
            return None

    def _stale_identity(self, identity, job):
        if not identity or identity == self.data.get("last_job_id"):
            return True
        stamp = self._timestamp_identity(identity)
        boundary = job.get("previous_terminal")
        return stamp is not None and boundary is not None and stamp < datetime.fromisoformat(boundary).timestamp() - 2

    def bind_fresh_minute(self, identity, changed, now):
        """Accept a new minute stamp even if idle was reported in that minute."""
        job = self.data["job"]
        if (not job or not job.get("explicit_start") or not job["valid"]
                or job.get("restored") or job.get("startup_closed") or job.get("job_id")
                or not identity or changed is None or identity == self.data.get("last_job_id")):
            return
        start = datetime.fromisoformat(job["start"]).timestamp()
        stamp = self._timestamp_identity(identity)
        if (stamp != int(start // 60) * 60 or not 0 <= now.timestamp() - start <= IDENTITY_GRACE
                or not start - 2 <= changed.timestamp() <= now.timestamp()
                or not self._stale_identity(identity, job)):
            return
        # A previous print in the same minute makes a rounded ID ambiguous.
        previous = self.data.get("last_outcome")
        if previous and datetime.fromisoformat(previous["end"]).timestamp() >= stamp:
            return
        job.update(job_id=identity, identity_seen=now.isoformat())
        self.trace(now, "identity", decision="bind_fresh_minute")

    def identity_action(self, identity, now, raw=None):
        """Distinguish late ID initialization from a real in-flight job change."""
        job = self.data["job"]
        if not job or self.data["category"] != "print" or not identity:
            return "ignore"
        current = job.get("job_id")
        if identity == current:
            return "same"
        if self._stale_identity(identity, job):
            return "stale"
        if not current:
            return "bind"
        # Only a continuously observed explicit start can reconcile provisional IDs.
        # A Bambu start timestamp may change when lengthy preparation ends.
        start = datetime.fromisoformat(job["start"]).timestamp()
        seen = job.get("identity_seen")
        raw = raw if raw is not None else self.data["status"]
        if (job.get("explicit_start") and job["valid"] and not job.get("restored")
                and seen and not job.get("startup_closed") and raw not in {"pause", "paused"}):
            age = now.timestamp() - start
            seen_age = now.timestamp() - datetime.fromisoformat(seen).timestamp()
            running_since = job.get("running_since")
            near_transition = (
                not running_since or
                (raw in RUNNING_STATES and
                 0 <= now.timestamp() - datetime.fromisoformat(running_since).timestamp() <= IDENTITY_STABLE)
            )
            if (0 <= age <= IDENTITY_GRACE and 0 <= seen_age <= IDENTITY_STABLE
                    and (not job.get("observed_preparation") or near_transition)):
                return "correct"
            # Extend the window only for actual timestamp identities during the
            # first preparation → running transition, not arbitrary job IDs.
            before = self._timestamp_identity(current)
            after = self._timestamp_identity(identity)
            if (job.get("observed_preparation") and raw in STARTUP_STATES
                    and near_transition and before is not None and after is not None
                    and current.partition(":")[0] == identity.partition(":")[0]
                    and before < after <= now.timestamp() + 5
                    and (
                        start - 2 <= before
                        # Real Bambu reports initially use the minute-rounded
                        # start, then a seconds-precision timestamp of the same
                        # preparation onset (often BEFORE HA observed prepare).
                        or (before == int(start // 60) * 60
                            and start - 60 < before <= start
                            and start - 60 < after <= start + 5)
                    )):
                return "correct"
        return "split"

    def _time_buckets(self, now):
        for p, k in keys(now).items():
            yield self.data["buckets"][p].setdefault(k, empty())

    def advance(self, now):
        if self.data["time_started"] is None:
            self.data["time_started"] = now.isoformat()
        if self.clock is not None and now.timestamp() > self.clock.timestamp():
            cursor = self.clock
            category = self.data["category"]
            while cursor.timestamp() < now.timestamp():
                midnight = datetime.combine(cursor.date() + timedelta(days=1), time.min, tzinfo=cursor.tzinfo)
                end = min((midnight, now), key=lambda x: x.timestamp())
                seconds = end.timestamp() - cursor.timestamp()
                if seconds <= 0:
                    break
                for bucket in [self.data["lifetime"], *self._time_buckets(cursor)]:
                    bucket["observed_seconds"] = bucket.get("observed_seconds", 0) + seconds
                    for kind in CATEGORIES:
                        bucket.setdefault(kind + "_seconds", 0.0)
                    bucket[category + "_seconds"] += seconds
                cursor = end
        if self.clock is None or now.timestamp() >= self.clock.timestamp():
            self.clock = now
        else:
            self._invalidate(now, "clock_reversed")
        if self.data["started"] is None:
            self.data["started"] = now.isoformat()
        for p, k in keys(now).items():
            b = self.data["buckets"][p]
            b.setdefault(k, empty())
            limit = {"day": 90, "week": 14, "month": 13, "year": 3}[p]
            for old in sorted(b)[:-limit]:
                del b[old]

    def _invalidate(self, now=None, reason=None):
        job = self.data["job"]
        if job is not None:
            if job["valid"] and now is not None and reason:
                self.trace(now, "job_invalidated", reason=reason)
            job["valid"] = False

    def meter(self, value, now, rate, *, gap_reason="meter_gap"):
        self.advance(now)
        previous = self.data["baseline"]
        previous_time = self.energy_clock
        self.energy_clock = now if value is not None else None
        self.meter_available = value is not None
        self.data["last_read"] = now.isoformat()
        if value is None:
            if not self.gap:
                self.data["meter_gaps"] += 1
            self.gap = self.data["gap"] = True
            if not self.gap or self.data.get("last_meter_event") != "unavailable":
                self.trace(now, "meter_unavailable")
            self.data["last_meter_event"] = "unavailable"
            self._invalidate(now, "meter_unavailable")
            return
        if self.data.pop("last_meter_event", None) == "unavailable":
            self.trace(now, "meter_available")
        self.data["baseline"] = value
        if previous is None:
            self.gap = self.data["gap"] = False
            return
        if value < previous:
            self.trace(now, "meter_reset")
            self.data["meter_gaps"] += 1
            self._invalidate(now, "meter_reset")
            self.gap = self.data["gap"] = False
            return
        delta = value - previous
        category = "unknown" if self.gap else self.data["category"]
        if self.gap:
            self._invalidate(now, gap_reason)
        self.gap = self.data["gap"] = False
        cost = delta * rate
        # Paired intervals only: no old energy divided by new operating time.
        # Across local midnight, energy cannot be split reliably, so include
        # interval only in larger periods that contain both endpoints.
        if category in ("standby", "print") and previous_time is not None:
            seconds = now.timestamp() - previous_time.timestamp()
            if seconds > 0:
                current_keys, old_keys = keys(now), keys(previous_time)
                paired = [self.data["lifetime"]] + [
                    self.data["buckets"][p][k] for p, k in current_keys.items() if old_keys[p] == k]
                for bucket in paired:
                    for key, amount in (("seconds", seconds), ("kwh", delta), ("cost", cost)):
                        field = "paired_" + category + "_" + key
                        bucket[field] = bucket.get(field, 0) + amount
        if not delta:
            return
        add(self.data["lifetime"], delta, cost, category)
        for p, k in keys(now).items():
            add(self.data["buckets"][p][k], delta, cost, category)
        if category == "print" and self.data["job"]:
            self.data["job"]["kwh"] += delta
            self.data["job"]["cost"] += cost

    def _new_job(self, now, valid, job_id):
        job = {"start": now.isoformat(), "kwh": 0.0, "cost": 0.0,
               "valid": valid, "job_id": None, "explicit_start": valid,
               "previous_terminal": self.data.get("last_terminal")}
        if not self._stale_identity(job_id, job):
            job["job_id"] = job_id
            job["identity_seen"] = now.isoformat()
        self.data["job"] = job
        self.trace(now, "job_started", valid=valid, identity_bound=bool(job["job_id"]), stale_id=bool(job_id and not job["job_id"]))

    def _outcome(self, outcome, now):
        job = self.data["job"]
        if job is None:
            return
        seconds = max(0, now.timestamp() - datetime.fromisoformat(job["start"]).timestamp())
        record = {"start": job["start"], "end": now.isoformat(), "seconds": seconds,
                  "kwh": job["kwh"], "cost": job["cost"], "outcome": outcome,
                  "restored": job.get("restored", False), "valid": job["valid"]}
        if job.get("name"):
            record["name"] = job["name"]
        buckets = [self.data["lifetime"], *self._time_buckets(now)]
        if outcome == "complete":
            record["watts"] = job["kwh"] * 3600000 / seconds
            record["cost_hour"] = job["cost"] * 3600 / seconds
            self.data["last"] = record
            self.data["history"] = ([record] + self.data["history"])[:100]
            for bucket in buckets:
                add_job(bucket, record)
        else:
            self.data["discarded_jobs"] += 1
            self.data["other_history"] = ([record] + self.data["other_history"])[:100]
            for bucket in buckets:
                field = outcome + "_jobs"
                bucket[field] = bucket.get(field, 0) + 1
        self.data["last_outcome"] = record
        self.trace(now, "job_outcome", outcome=outcome, valid=job["valid"], kwh=round(job["kwh"], 6), seconds=round(seconds))
        if job.get("job_id"):
            self.data["last_job_id"] = job["job_id"]
        self.data["job"] = None

    def identity(self, job_id, now, raw=None):
        action = self.identity_action(job_id, now, raw)
        if action in ("same", "ignore"):
            return action
        job = self.data["job"]
        if action != "stale" or not job.get("stale_reported"):
            self.trace(now, "identity", decision=action)
        if action == "stale":
            job["stale_reported"] = True
        if action == "split":
            self._invalidate(now, "identity_changed")
            self._outcome("interrupted", now)
            self._new_job(now, False, job_id)
        elif action in ("bind", "correct"):
            job["job_id"] = job_id
            job["identity_seen"] = now.isoformat()
        return action

    def status(self, raw, category, terminal, now, job_id=None):
        self.advance(now)
        old = self.data["category"]
        job = self.data["job"]
        if raw != self.data["status"] or category != old:
            known = {"prepare", "init", "slicing", "running", "printing", "pause", "paused", "finish", "finished",
                     "complete", "completed", "idle", "ready", "standby", "offline", "off", "failed", "error",
                     "cancelled", "canceled", "aborted", "unknown", "unavailable", "on"}
            self.trace(now, "status", previous=old, category=category, status=raw if raw in known else "custom",
                       terminal=terminal)
        if category in ("standby", "off") and (old != category or job is not None):
            self.data["last_terminal"] = now.isoformat()
        if category == "print":
            if job is None:
                self._new_job(now, old in ("standby", "off") and self.meter_available, job_id)
            else:
                self.identity(job_id, now, raw)
            active = self.data["job"]
            if raw in PREPARATION_STATES and not active.get("running_since") and not active.get("startup_closed"):
                active["observed_preparation"] = True
            elif raw in RUNNING_STATES:
                active.setdefault("running_since", now.isoformat())
            else:
                # A pause or another phase must never reopen the startup window.
                active["startup_closed"] = True
        elif category == "unknown":
            self._invalidate(now, "status_unknown")
        elif job is not None:
            seconds = now.timestamp() - datetime.fromisoformat(job["start"]).timestamp()
            if terminal == "finish" and job.get("job_id"):
                match = job_id == job["job_id"]
                self.trace(now, "identity_final", matches_active=match, present=bool(job_id))
                if not match and (job_id or job.get("bridged") or job.get("restored")):
                    self._invalidate(now, "final_identity_unverified")
            if job_id and job.get("job_id") and job_id != job["job_id"] and not self._stale_identity(job_id, job):
                outcome = "interrupted"
            elif terminal == "finish":
                outcome = "complete" if job["valid"] and seconds > 0 and self.meter_available else "incomplete"
            else:
                outcome = "aborted" if terminal == "failed" else "interrupted"
            self._outcome(outcome, now)
        if old != category:
            self.energy_clock = now if self.meter_available and self.energy_clock == now else None
        self.data["status"], self.data["category"] = raw, category

    def resume(self, value, raw, category, terminal, now, rate, job_id=None):
        job = self.data["job"]
        baseline = self.data["baseline"]
        last_read = self.data.get("last_read")
        seen = job.get("identity_seen") if job else None
        stable = not seen or bool(last_read and datetime.fromisoformat(last_read).timestamp() -
                                  datetime.fromisoformat(seen).timestamp() >= IDENTITY_STABLE)
        prepared_only = job and job.get("observed_preparation") and not job.get("running_since")
        reliable = (stable and not prepared_only and job and job.get("valid") and job_id and job.get("job_id") == job_id
                    and category == "print" and self.data["category"] == "print"
                    and baseline is not None and value is not None and value >= baseline
                    and not self.gap and last_read
                    and now.timestamp() >= datetime.fromisoformat(last_read).timestamp())
        self.trace(now, "resume", decision="restored" if reliable else "conservative",
                   active=category == "print", saved_job=bool(job), identity_match=bool(job and job_id and job.get("job_id") == job_id),
                   meter_available=value is not None, counter_monotonic=bool(value is not None and baseline is not None and value >= baseline))
        if reliable:
            job["restored"] = True
            self.meter(value, now, rate)
            self.status(raw, category, terminal, now, job_id)
            return
        if baseline is not None:
            self.gap = self.data["gap"] = True
            self._invalidate(now, "restore_unverified")
        self.data["category"] = "unknown"
        # A newly observed active job cannot be identified as the old one.
        if job and (category == "print" or terminal == "finish") and (not job_id or job.get("job_id") != job_id):
            self._outcome("interrupted", now)
        self.meter(value, now, rate)
        self.status(raw, category, terminal, now, job_id)

    def metadata(self, name, remaining):
        self.remaining = remaining
        job = self.data["job"]
        if job is not None and self.data["category"] == "print" and name:
            job["name"] = str(name)[:255]

    def record_power(self, value, now):
        """Keep peak observed watts per actual hour (including DST distinction)."""
        self.power = value
        hour = int(now.timestamp()) // 3600
        points = self.data["power_hours"]
        if value is not None:
            key = str(hour)
            points[key] = max(points.get(key, 0), value)
        for key in list(points):
            if int(key) < hour - 23 or int(key) > hour:
                del points[key]

    def power_history(self, now):
        hour = int(now.timestamp()) // 3600
        return [{"hour": int(k) * 3600, "watts": v}
                for k, v in sorted(self.data["power_hours"].items(), key=lambda p: int(p[0]))
                if hour - 23 <= int(k) <= hour]

    def snapshot(self, now, rate=None):
        self.advance(now)
        current, previous = keys(now), prior(now)
        b = self.data["buckets"]
        periods = {p: {"key": current[p], "current": time_metrics(b[p][current[p]]),
                       "previous_key": previous[p], "previous": time_metrics(b[p][previous[p]]) if previous[p] in b[p] else None}
                   for p in PERIODS}
        job = deepcopy(self.data["job"])
        if job is not None:
            seconds = max(0, now.timestamp() - datetime.fromisoformat(job["start"]).timestamp())
            for private in ("job_id", "identity_seen", "previous_terminal", "explicit_start", "stale_reported", "bridged"):
                job.pop(private, None)
            job.update(seconds=seconds, remaining_seconds=self.remaining,
                       watts=None, cost_hour=None, predicted_kwh=None, predicted_cost=None)
            if job["valid"] and self.meter_available and seconds > 0 and self.data["category"] == "print":
                job["watts"] = job["kwh"] * 3600000 / seconds
                job["cost_hour"] = job["cost"] * 3600 / seconds
                if self.remaining is not None and self.remaining > 0 and seconds >= 60 and job["kwh"] > 0:
                    job["predicted_kwh"] = job["kwh"] + job["kwh"] / seconds * self.remaining
                    if rate is not None:
                        job["predicted_cost"] = job["cost"] + (job["predicted_kwh"] - job["kwh"]) * rate
        return {"schema": 1, "time_started": self.data["time_started"], "started": self.data["started"], "status": self.data["status"],
                "category": self.data["category"], "meter_available": self.meter_available,
                "power": self.power, "job": job,
                "last": deepcopy(self.data["last"]), "history": deepcopy(self.data["history"]),
                "other_history": deepcopy(self.data["other_history"]), "last_outcome": deepcopy(self.data["last_outcome"]),
                "lifetime": time_metrics(self.data["lifetime"]), "periods": periods,
                "daily": [{"date": k, **v} for k,v in sorted(b["day"].items())],
                "monthly": [{"date": k, **v} for k,v in sorted(b["month"].items())],
                "power_hours": self.power_history(now),
                "meter_gaps": self.data["meter_gaps"], "discarded_jobs": self.data["discarded_jobs"]}
