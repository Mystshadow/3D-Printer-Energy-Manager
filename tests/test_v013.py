"""Notifications: formatting, optional links and backward-compatible targets."""
import unittest
from test_v011 import notify

class Notification(unittest.TestCase):
    def setUp(self):
        self.job = dict(name="Bed scraper", seconds=660, kwh=.017, cost=.004318, watts=89.8)
        self.path = "/dashboard-example/printers"
        self.cfg = dict(notify_action="notify.mobile_app_phone", notify_dashboard_path=self.path, precision="3", currency="EUR")

    def test_mobile_payload_de(self):
        service, payload = notify.notification_payload("X1C", self.job, self.cfg, "EUR", "de")
        self.assertEqual(service, "mobile_app_phone")
        self.assertEqual(payload["title"], "✅ X1C – Druck abgeschlossen")
        for line in ("📦 Bed scraper", "⏱️ Druckdauer: 0 h 11 min", "⚡ Stromverbrauch: 0,017 kWh", "📊 Ø Leistung: 89,8 W", "🔌 Stromkosten: 0,004 €", "Antippen"):
            self.assertIn(line, payload["message"])
        self.assertEqual(payload["data"]["url"], self.path)
        self.assertEqual(payload["data"]["clickAction"], self.path)
        self.assertEqual(payload["data"]["actions"][0], dict(action="URI", title="Druckdetails", uri=self.path))

    def test_english_and_other_currency(self):
        service, payload = notify.notification_payload("H2C", self.job, {**self.cfg,"currency":"USD","precision":"2"}, "EUR", "en")
        self.assertEqual(payload["title"], "✅ H2C – Print completed")
        self.assertIn("0.02 kWh",payload["message"])
        self.assertIn("0.00 USD",payload["message"])
        self.assertEqual(payload["data"]["actions"][0]["title"],"Print details")

    def test_old_config_without_dashboard(self):
        service,payload = notify.notification_payload("H2C", self.job, {"notify_action":"notify.mobile_app_phone"})
        self.assertNotIn("data", payload)
        self.assertNotIn("Tap", payload["message"])

    def test_non_mobile_action_no_mobile_metadata(self):
        service,payload = notify.notification_payload("H2C", self.job, {**self.cfg,"notify_action":"notify.email"})
        self.assertEqual(service, "email")
        self.assertNotIn("data",payload)
        self.assertNotIn("Tap",payload["message"])

    def test_generic_target_printer_in_message(self):
        service,payload = notify.notification_payload("H2C", self.job, {**self.cfg,"notify_action":"","notify_entity":"notify.email"}, "EUR", "de")
        self.assertEqual(service, "send_message")
        self.assertEqual(payload["entity_id"], "notify.email")
        self.assertTrue(payload["message"].startswith("✅ H2C – Druck abgeschlossen"))
        self.assertNotIn("data",payload)
        self.assertNotIn("Antippen",payload["message"])

    def test_optional_name(self):
        title,msg=notify.print_message("H2C", {**self.job,"name":None}, {}, "EUR","de")
        self.assertNotIn("📦",msg)
        self.assertNotIn("None",msg)

    def test_no_target(self):
        for config in ({}, {"notify_action":"notify.notify"}, {"notify_action":"notify.send_message"}):
            self.assertIsNone(notify.notification_payload("X1C",self.job,config))

    def test_valid_paths(self):
        for path in ("",None,self.path,"/lovelace/printer?tab=history#stats"):
            self.assertTrue(notify.valid_dashboard_path(path),path)
        for path in ("https://example.com","//example.com","/%2fexample.com","/\\example.com","/abc\nxyz","/%0aabc","dashboard/printers"):
            self.assertFalse(notify.valid_dashboard_path(path),path)
            _,payload=notify.notification_payload("X1C",self.job,{**self.cfg,"notify_dashboard_path":path})
            self.assertNotIn("data",payload)

if __name__=="__main__": unittest.main()
