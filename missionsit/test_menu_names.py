# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests that the app's desk records take no name that Frappe uses, and that the upgrade parts the two Contacts
menus."""

import json
from pathlib import Path

import frappe
from frappe.modules.import_file import import_file_by_path
from frappe.tests import IntegrationTestCase

from missionsit.patches import name_contacts_menu_apart

OURS, FRAPPES = "Ministry Contacts", "Contacts"


def get_shipped(app: str) -> set[tuple[str, str]]:
	"""The type and name, in lower case, of every record that *app* ships as a file."""
	shipped = set()
	root = Path(frappe.get_app_path(app))
	for path in root.glob("**/*.json"):
		if {"node_modules", "public", "frontend"} & set(path.relative_to(root).parts):
			continue
		try:
			doc = json.loads(path.read_text())
		except ValueError:
			continue
		if isinstance(doc, dict) and doc.get("doctype") and doc.get("name"):
			shipped.add((doc["doctype"], str(doc["name"]).lower()))
	return shipped


class TestMenuNames(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("menu_names")
		self.addCleanup(frappe.clear_cache)
		self.addCleanup(frappe.db.rollback, save_point="menu_names")

	def assert_menus_apart(self):
		self.assertEqual(frappe.db.get_value("Sidebar", OURS, "module"), "Mit Contacts")
		self.assertEqual(frappe.db.get_value("Page", "ministry-contacts", "module"), "Mit Contacts")
		for dock, sidebar in (("missionsit", OURS), ("frappe", FRAPPES)):
			links = [item.link_to for item in frappe.get_doc("Dock", dock).items if item.title == FRAPPES]
			self.assertEqual(links, [sidebar], dock)

	def test_no_record_takes_a_name_of_frappes(self):
		frappes, ours = get_shipped("frappe"), get_shipped("missionsit")
		self.assertIn(("Sidebar", "contacts"), frappes)
		self.assertIn(("Sidebar", OURS.lower()), ours)
		self.assertFalse(frappes & ours)
		# A module without a menu of its own answers to its name as well.
		modules = {name.lower() for name in frappe.get_module_list("frappe")}
		self.assertFalse({name for doctype, name in ours if doctype == "Sidebar"} & modules)

	def test_both_menus_are_on_the_site(self):
		self.assert_menus_apart()
		self.assertEqual(frappe.db.get_value("Sidebar", FRAPPES, "module"), FRAPPES)
		self.assertIn("Address", [item.link_to for item in frappe.get_doc("Sidebar", FRAPPES).items])

	def test_upgrade_parts_the_menus_and_keeps_changes(self):
		# A site from before: one menu, ours, which both bars open.
		frappe.db.delete("Sidebar Item", {"parent": FRAPPES, "parenttype": "Sidebar"})
		frappe.db.delete("Sidebar", {"name": FRAPPES})
		frappe.rename_doc("Sidebar", OURS, FRAPPES, force=True, show_alert=False, rebuild_search=False)
		frappe.rename_doc(
			"Page", "ministry-contacts", "contacts", force=True, show_alert=False, rebuild_search=False
		)
		layer = frappe.get_doc(
			{"doctype": "Custom Sidebar", "sidebar": FRAPPES, "module": "Mit Contacts", "label": "People"}
		).insert()

		name_contacts_menu_apart.execute()
		self.assert_menus_apart()
		self.assertFalse(frappe.db.exists("Sidebar", FRAPPES))
		self.assertFalse(frappe.db.exists("Page", "contacts"))
		self.assertEqual(frappe.db.get_value("Custom Sidebar", layer.name, "sidebar"), OURS)
		home = frappe.get_doc("Sidebar", OURS).items[0]
		self.assertEqual((home.label, home.link_to), ("Home", "ministry-contacts"))

		# Migrate then loads Frappe's menu, and a second run changes nothing.
		import_file_by_path(frappe.get_app_path("frappe", "contacts", "sidebar", "contacts", "contacts.json"))
		name_contacts_menu_apart.execute()
		self.assert_menus_apart()
		self.assertEqual(frappe.db.get_value("Sidebar", FRAPPES, "module"), FRAPPES)
