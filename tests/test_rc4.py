"""Fresh minute IDs, cached-state reconciliation and final checks."""
import unittest
from test_rc3 import Replay


class Identification(unittest.TestCase):
    def setUp(self):
        r = self.r = Replay(self)
        r.event(1, "switch.printer", "off")
        r.event(2, "switch.printer", "on")
        r.event(22, "sensor.status", "idle")

    def start(self):
        r = self.r
        r.event(24, "sensor.status", "prepare")
        r.id(24.004, 0)
        r.event(25, "sensor.status", "running")
        return r

    def test_nine_recoveries(self):
        r = self.start()
        self.assertEqual(r.events("identity")[-1]["decision"], "bind_fresh_minute")
        for i, duration in enumerate([67, 8, 106, 15, 10, 26, 68, 9, 17]):
            t = 600 + i * 200
            r.event(t, "sensor.status", "offline")
            r.event(t + 1, "sensor.energy", 10 + (i + 1) / 100)
            r.event(t + duration, "sensor.status", "running")
        r.event(2400, "sensor.energy", 10.12)
        r.event(2500, "sensor.status", "finish")
        self.assertEqual(len(r.events("status_gap_resolved")), 9)
        self.assertTrue(r.events("identity_final")[-1]["matches_active"])
        self.assertEqual(r.tr.meter.data["last"]["outcome"], "complete")
        self.assertAlmostEqual(r.tr.meter.data["last"]["kwh"], .12)
        self.assertAlmostEqual(r.tr.meter.data["last"]["cost"], .042)
        self.assertFalse(r.tr.meter.data["other_history"])

    def test_unchanged_cached_stamp(self):
        r = self.r
        r.go(25)
        r.states["sensor.id"] = r.state("sensor.id", r.start.isoformat())
        r.event(34, "sensor.status", "prepare")
        r.go(60)
        r.tr.tick(r.now)
        self.assertIsNone(r.tr.meter.data["job"]["job_id"])

    def test_same_minute_previous_job(self):
        r = self.r
        r.event(22.1, "sensor.status", "running")
        r.event(23, "sensor.status", "finish")
        self.start()
        self.assertIsNone(r.tr.meter.data["job"]["job_id"])

    def test_id_before_status(self):
        r = self.r
        r.id(23.99, 0)
        r.event(24, "sensor.status", "prepare")
        self.assertEqual(r.tr.meter.data["job"]["job_id"], r.tr.read_identity())

    def test_tick_recovers_missed_id_signal(self):
        r = self.r
        r.event(24, "sensor.status", "prepare")
        r.go(25)
        r.states["sensor.id"] = r.state("sensor.id", r.start.isoformat())
        r.go(30)
        r.tr.tick(r.now)
        self.assertEqual(r.tr.meter.data["job"]["job_id"], r.tr.read_identity())

    def test_final_missing_after_gap(self):
        r = self.start()
        r.event(50, "sensor.status", "offline")
        r.event(60, "sensor.status", "running")
        r.event(100, "sensor.id", "unavailable")
        r.finish()
        self.assertEqual(r.events("job_outcome")[-1]["outcome"], "incomplete")

    def test_lost_start_stays_incomplete(self):
        r = self.r
        r.event(23, "sensor.status", "offline")
        r.event(24, "sensor.status", "running")
        r.id(24.004, 0)
        r.finish()
        self.assertEqual(r.events("job_outcome")[-1]["outcome"], "incomplete")

    def test_meter_reset_stays_incomplete(self):
        r = self.start()
        r.event(35, "sensor.energy", 0)
        r.finish()
        self.assertEqual(r.events("job_outcome")[-1]["outcome"], "incomplete")
