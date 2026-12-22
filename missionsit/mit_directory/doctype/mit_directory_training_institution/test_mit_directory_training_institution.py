# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the shared directory lists that every missionary adds to: Training Institutions, Member
Care Providers, and the places of their own: the On the Road lists, Embassies, Christian Camps and
Hospitals. Also the patch that links each typed Missionary Training institution."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.patches import link_training_institutions

INSTITUTION = "Mit Directory Training Institution"
PROVIDER = "Mit Directory Member Care Provider"
# Each shared list, with the fields a new entry needs.
SHARED_LISTS = {
	INSTITUTION: {"institution_name": "Shared Test School", "institution_type": "Seminary"},
	PROVIDER: {"provider_name": "Shared Test Doctor", "provider_type": "Doctor"},
	"Mit Directory Camping RV": {"place_name": "Shared Test Camp"},
	"Mit Directory Spring Water": {"place_name": "Shared Test Spring"},
	"Mit Directory Food Pantries": {"place_name": "Shared Test Pantry"},
	"Mit Directory Embassies": {"place_name": "Shared Test Embassy"},
	"Mit Directory Christian Camps": {"place_name": "Shared Test Camp Ground"},
	"Mit Directory Hospitals": {"place_name": "Shared Test Hospital"},
	"Mit Directory Laundromats": {"place_name": "Shared Test Laundry"},
	"Mit Directory Rest Areas": {"place_name": "Shared Test Rest Area"},
}


def make_user(email: str, role: str) -> str:
	return (
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email.split("@")[0],
				"send_welcome_email": 0,
				"roles": [{"role": role}],
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


class TestSharedDirectoryLists(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.user_a = make_user("shared-a@example.com", "Missionary")
		cls.user_b = make_user("shared-b@example.com", "Missionary")
		cls.admin = make_user("shared-admin@example.com", "Organization Admin")
		cls.missionary = (
			frappe.get_doc(
				{
					"doctype": "Mit Directory Missionaries",
					"missionary_name": "Shared Test A",
					"user": cls.user_a,
				}
			)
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

	def test_missionary_changes_only_own_entries(self):
		for doctype, fields in SHARED_LISTS.items():
			frappe.set_user(self.user_a)
			name = frappe.get_doc({"doctype": doctype, **fields}).insert().name
			self.assertTrue(frappe.has_permission(doctype, "write", name), doctype)
			frappe.set_user(self.user_b)
			self.assertIn(name, frappe.get_list(doctype, pluck="name"), doctype)
			self.assertFalse(frappe.has_permission(doctype, "write", name), doctype)
			frappe.set_user(self.admin)
			self.assertTrue(frappe.has_permission(doctype, "write", name), doctype)

	def test_patch_links_typed_institutions(self):
		training = frappe.get_doc(
			{
				"doctype": "Mit Missionary Training",
				"training_name": "Shared Test Course",
				"training_type": "Language School",
				"missionary": self.missionary,
			}
		).insert(ignore_permissions=True)
		frappe.db.set_value(training.doctype, training.name, "institution", "Shared Test Language House")

		link_training_institutions.execute()
		link_training_institutions.execute()

		institution = frappe.db.get_value(training.doctype, training.name, "institution")
		self.assertEqual(
			frappe.db.get_value(INSTITUTION, institution, ["institution_name", "institution_type"]),
			("Shared Test Language House", "Language School"),
		)
		self.assertEqual(frappe.db.count(INSTITUTION, {"institution_name": "Shared Test Language House"}), 1)
