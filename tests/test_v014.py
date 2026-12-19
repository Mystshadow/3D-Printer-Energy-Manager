"""Regression tests for the unified notification target picker."""
import unittest
from test_v011 import load, notify

targets=load("notify_targets")

class NotificationPicker(unittest.TestCase):
    def setUp(self):
        self.services={"notify":object(),"send_message":object(),"mobile_app_test_phone":object(),"email":object()}
        self.entities={"notify.test_phone":"Test phone","notify.email":"Email"}
        self.old={"notify_entity":"notify.test_phone","notify_action":"","notify_dashboard_path":"/printers/0"}
        self.job=dict(name="Bed scraper",seconds=660,kwh=.017,cost=.004318,watts=89.8)

    def test_existing_entity_selected(self):
        selected=targets.selected_target(self.old)
        self.assertEqual(selected,"entity:notify.test_phone")
        opts=targets.target_choices(self.services,self.entities,self.old,"de")
        self.assertIn(selected,{o["value"] for o in opts})
        self.assertEqual(opts[0],{"value":"off","label":"Keine Benachrichtigung"})

    def test_switch_from_entity_to_mobile_action(self):
        new={**self.old,**targets.target_config("action:notify.mobile_app_test_phone")}
        self.assertEqual(new["notify_entity"],"")
        self.assertEqual(targets.selected_target(new),"action:notify.mobile_app_test_phone")
        service,payload=notify.notification_payload("H2C",self.job,new,"EUR","de")
        self.assertEqual(service,"mobile_app_test_phone")
        self.assertEqual(payload["data"]["url"],self.old["notify_dashboard_path"])

    def test_switch_from_mobile_action_to_entity(self):
        old={**self.old,**targets.target_config("action:notify.mobile_app_test_phone")}
        new={**old,**targets.target_config("entity:notify.test_phone")}
        self.assertEqual(new["notify_action"],"")
        service,payload=notify.notification_payload("H2C",self.job,new)
        self.assertEqual(service,"send_message")
        self.assertNotIn("data",payload)

    def test_disable_overrides_existing_base_and_options(self):
        options=targets.target_config("off")
        self.assertEqual(options,{"notify_action":"","notify_entity":""})
        self.assertIsNone(notify.notification_payload("H2C",self.job,{**self.old,**options}))

    def test_same_id_is_not_confused(self):
        opts=targets.target_choices(self.services,self.entities,{})
        values=[o["value"] for o in opts]
        self.assertEqual(len(values),len(set(values)))
        self.assertIn("action:notify.email",values)
        self.assertIn("entity:notify.email",values)
        self.assertNotIn("action:notify.notify",values)
        self.assertNotIn("action:notify.send_message",values)

    def test_only_saved_missing_target_remains_listed(self):
        old={"notify_action":"notify.mobile_app_old_phone"}
        opts=targets.target_choices({}, {}, old, "de")
        self.assertEqual(len(opts),2)
        self.assertIn("derzeit nicht registriert",opts[1]["label"])
        self.assertEqual(opts[1]["value"],targets.selected_target(old))

    def test_malformed_targets_not_accepted(self):
        for v in ("",None,"notify.iphone","action:notify.notify","action:notify.send_message","entity:sensor.test","abc:notify.test"):
            with self.assertRaises(ValueError):
                targets.target_config(v)

    def test_legacy_conflict_resolves_to_existing_runtime_preference(self):
        self.assertEqual(targets.selected_target({**self.old,"notify_action":"notify.email"}),"entity:notify.test_phone")

    def test_no_targets_still_allows_disabling(self):
        self.assertEqual(targets.target_choices({}, {}, {}, "en"),[{"value":"off","label":"No notifications"}])

if __name__=="__main__": unittest.main()
