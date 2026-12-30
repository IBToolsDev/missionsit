# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the settings pages of Configs: a module page reads as the app's old numbers until it is saved,
a saved number reaches the module's home, a switch turned off stops its daily job, and Configs Settings
lists the questions and articles on its help tabs. The Configs home flips the daily jobs for those who may
edit them."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.mit_configs.doctype.mit_configs_settings.mit_configs_settings import get_help
from missionsit.mit_configs.page.configs import configs
from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_deputation.page.deputation import deputation
from missionsit.mit_prayer_wall.doctype.mit_prayer_commitment import mit_prayer_commitment
from missionsit.mit_trips import reminders

MODULES = (
	"Contacts",
	"Correspondence",
	"Deputation",
	"Directory",
	"Furlough",
	"Marketplace",
	"Missionary",
	"Outreach",
	"Prayer Wall",
	"Stewardship",
	"Tentmaker",
	"Trips",
)


def set_value(doctype: str, fieldname: str, value) -> None:
	frappe.db.set_single_value(doctype, fieldname, value)
	frappe.clear_document_cache(doctype, doctype)


class TestConfigsSettings(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		for module in MODULES:
			frappe.clear_document_cache(f"Mit Configs {module} Settings", f"Mit Configs {module} Settings")

	def test_each_module_has_a_page_that_reads_its_defaults(self):
		for module in MODULES:
			doctype = f"Mit Configs {module} Settings"
			settings = ModuleSettings(doctype)
			for field in frappe.get_meta(doctype).fields:
				if field.fieldtype == "Int":
					self.assertEqual(getattr(settings, field.fieldname), int(field.default), doctype)
				elif field.fieldtype == "Check" and field.default != "0":
					self.assertTrue(getattr(settings, field.fieldname), doctype)

	def test_an_empty_number_reads_as_its_default(self):
		set_value("Mit Configs Trips Settings", "soon_days", 0)
		self.assertEqual(ModuleSettings("Mit Configs Trips Settings").soon_days, 60)

	def test_a_saved_number_reaches_the_home(self):
		set_value("Mit Configs Deputation Settings", "ahead_days", 21)
		hints = [stat.get("hint") for stat in deputation.get_home()["stats"]]
		self.assertIn("next 21 days", hints)

	def test_a_switch_turned_off_stops_its_daily_job(self):
		set_value("Mit Configs Trips Settings", "send_reminders", 0)
		set_value("Mit Configs Prayer Wall Settings", "send_reminders", 0)
		self.assertEqual(reminders.send_reminders(), 0)
		self.assertEqual(mit_prayer_commitment.send_reminders(), 0)

	def test_an_unknown_field_is_an_error(self):
		with self.assertRaises(AttributeError):
			self.assertIsNone(ModuleSettings("Mit Configs Trips Settings").no_such_field)

	def test_help_tabs_list_questions_and_articles(self):
		found = get_help()
		self.assertEqual(len(found["faqs"]), frappe.db.count("Mit Configs Faq"))
		self.assertIsNotNone(found["articles"])
		self.assertTrue(found["can_add_faq"])

	def test_the_home_flips_a_daily_job(self):
		self.assertEqual(
			configs.set_daily_job("prayer_reminders", 0), {"field": "prayer_reminders", "on": False}
		)
		self.assertFalse(ModuleSettings("Mit Configs Prayer Wall Settings").send_reminders)

	def test_a_missionary_cannot_flip_a_daily_job(self):
		frappe.set_user("paul@example.com")
		self.assertNotIn("daily_jobs", {s["key"] for s in configs.get_home()["sections"]})
		with self.assertRaises(frappe.PermissionError):
			configs.set_daily_job("trip_reminders", 0)
