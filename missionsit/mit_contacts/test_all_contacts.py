# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for missionsit.mit_contacts.all_contacts: every contact has one row in All Contacts, and a new
contact made there creates the real record."""

import json
from pathlib import Path

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.mit_contacts import all_contacts
from missionsit.mit_contacts.all_contacts import ALL, CONTACT_DOCTYPES


def get_row(doctype: str, name: str):
	"""The All Contacts row of the contact *doctype* *name*, or None."""
	found = frappe.get_all(ALL, {"contact_doctype": doctype, "contact": name}, pluck="name")
	return frappe.get_doc(ALL, found[0]) if len(found) == 1 else None


class TestAllContacts(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.missionary = (
			frappe.get_doc({"doctype": "Mit Directory Missionaries", "missionary_name": "All Contacts Test"})
			.insert(ignore_permissions=True)
			.name
		)

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")

	def make_family(self, name: str = "All Test Family"):
		return frappe.get_doc(
			{
				"doctype": "Mit Contacts Family",
				"contact_name": name,
				"missionary": self.missionary,
				"email": "family@example.com",
				"phone": "555-0100",
			}
		).insert()

	def test_saving_a_contact_writes_its_row(self):
		family = self.make_family()
		row = get_row(family.doctype, family.name)
		self.assertEqual(
			(row.contact_name, row.missionary, row.email, row.phone),
			("All Test Family", self.missionary, "family@example.com", "555-0100"),
		)

		family.contact_name = "All Test Family Renamed"
		family.phone = "555-0199"
		family.save()
		row = get_row(family.doctype, family.name)
		self.assertEqual((row.contact_name, row.phone), ("All Test Family Renamed", "555-0199"))

	def test_supporter_row_shows_mobile_when_there_is_no_phone(self):
		supporter = frappe.get_doc(
			{
				"doctype": "Mit Contacts Supporter",
				"full_name": "All Test Supporter",
				"missionary": self.missionary,
				"mobile_no": "555-0111",
			}
		).insert()
		row = get_row(supporter.doctype, supporter.name)
		self.assertEqual((row.contact_name, row.phone), ("All Test Supporter", "555-0111"))

	def test_any_phone_the_contact_keeps_reaches_its_row(self):
		phone = "+1 (555) 010-0100 ext. 2, evenings"
		supporter = frappe.get_doc(
			{
				"doctype": "Mit Contacts Supporter",
				"full_name": "All Test Long Phone",
				"missionary": self.missionary,
				"phone": phone,
			}
		).insert()
		self.assertEqual(get_row(supporter.doctype, supporter.name).phone, phone)

		frappe.db.delete(ALL, {"contact_doctype": supporter.doctype, "contact": supporter.name})
		all_contacts.fill_all()
		self.assertEqual(get_row(supporter.doctype, supporter.name).phone, phone)

	def test_organization_admin_sees_only_the_kinds_they_may_read(self):
		admin = frappe.get_doc(
			{
				"doctype": "User",
				"email": "all-contacts-org-admin@example.com",
				"first_name": "All Contacts Admin",
				"send_welcome_email": 0,
				"roles": [{"role": "Organization Admin"}],
			}
		).insert(ignore_permissions=True)
		organization = frappe.get_doc(
			{
				"doctype": "Mit Directory Organizations",
				"organization_name": "All Contacts Agency",
				"admin_user": admin.name,
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value("Mit Directory Missionaries", self.missionary, "organization", organization.name)
		family = get_row("Mit Contacts Family", self.make_family("All Test Admin Family").name)
		supporter = frappe.get_doc(
			{
				"doctype": "Mit Contacts Supporter",
				"full_name": "All Test Hidden",
				"missionary": self.missionary,
			}
		).insert()
		hidden = get_row(supporter.doctype, supporter.name)
		self.assertFalse(frappe.has_permission(supporter.doctype, "read", user=admin.name))

		frappe.set_user(admin.name)
		names = set(frappe.get_list(ALL, pluck="name", limit_page_length=0))
		self.assertIn(family.name, names)
		self.assertNotIn(hidden.name, names)
		self.assertFalse(frappe.has_permission(ALL, "read", doc=hidden, user=admin.name))
		self.assertTrue(frappe.has_permission(ALL, "read", doc=family, user=admin.name))

	def test_deleting_a_contact_drops_its_row(self):
		family = self.make_family("All Test Gone")
		self.assertTrue(get_row(family.doctype, family.name))
		frappe.delete_doc(family.doctype, family.name)
		self.assertFalse(frappe.db.exists(ALL, {"contact_doctype": family.doctype, "contact": family.name}))

	def test_new_contact_creates_the_record(self):
		row = frappe.get_doc(
			{
				"doctype": ALL,
				"contact_doctype": "Mit Contacts Friends",
				"contact_name": "All Test Friend",
				"missionary": self.missionary,
				"email": "friend@example.com",
				"phone": "555-0122",
			}
		).insert()
		friend = frappe.get_doc("Mit Contacts Friends", row.contact)
		self.assertEqual(
			(friend.contact_name, friend.missionary, friend.email, friend.phone),
			("All Test Friend", self.missionary, "friend@example.com", "555-0122"),
		)
		self.assertEqual(frappe.db.count(ALL, {"contact_doctype": friend.doctype, "contact": friend.name}), 1)

	def test_new_supporter_from_all_gets_the_phone(self):
		row = frappe.get_doc(
			{
				"doctype": ALL,
				"contact_doctype": "Mit Contacts Supporter",
				"contact_name": "All Test New Supporter",
				"missionary": self.missionary,
				"phone": "555-0133",
			}
		).insert()
		supporter = frappe.get_doc("Mit Contacts Supporter", row.contact)
		self.assertEqual((supporter.full_name, supporter.phone), ("All Test New Supporter", "555-0133"))

	def test_unknown_contact_doctype_is_refused(self):
		row = frappe.get_doc(
			{
				"doctype": ALL,
				"contact_doctype": "User",
				"contact_name": "Nobody",
				"missionary": self.missionary,
			}
		)
		with self.assertRaises(frappe.ValidationError):
			row.insert()

	def test_row_is_not_edited_by_hand(self):
		family = self.make_family("All Test Fixed")
		row = get_row(family.doctype, family.name)
		row.contact_name = "Changed Here"
		with self.assertRaises(frappe.ValidationError):
			row.save()
		self.assertEqual(frappe.db.get_value(ALL, row.name, "contact_name"), "All Test Fixed")

	def test_fill_all_adds_missing_rows_once(self):
		family = self.make_family("All Test Backfill")
		frappe.db.delete(ALL, {"contact_doctype": family.doctype, "contact": family.name})
		all_contacts.fill_all()
		all_contacts.fill_all()
		self.assertEqual(frappe.db.count(ALL, {"contact_doctype": family.doctype, "contact": family.name}), 1)

	def test_contact_doctype_options_match_contact_doctypes(self):
		path = Path(__file__).parent / "doctype" / "mit_contacts_all" / "mit_contacts_all.json"
		field = next(f for f in json.loads(path.read_text())["fields"] if f["fieldname"] == "contact_doctype")
		self.assertEqual([o for o in field["options"].split("\n") if o], sorted(CONTACT_DOCTYPES))

	def test_task_contact_options_match_contact_doctypes(self):
		path = (
			Path(frappe.get_app_path("missionsit"))
			/ "mit_correspondence"
			/ "doctype"
			/ "mit_correspondence_ministry_task"
			/ "mit_correspondence_ministry_task.json"
		)
		field = next(f for f in json.loads(path.read_text())["fields"] if f["fieldname"] == "contact_doctype")
		self.assertEqual(
			[o for o in field["options"].split("\n") if o],
			sorted(set(CONTACT_DOCTYPES) - {"Mit Contacts Supporter"}),
		)
