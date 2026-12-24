# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the patch that gives customized church permissions the rows at permission level 1."""

import frappe
from frappe.client import get as get_church
from frappe.permissions import add_user_permission, setup_custom_perms
from frappe.tests import IntegrationTestCase

from missionsit.patches.add_custom_church_contact_permissions import CHURCH, execute

FIELDS = ["role", "read", "write"]


class TestAddCustomChurchContactPermissions(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.clear_cache, doctype=CHURCH)
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.set_user("Administrator")

	def test_customized_permissions_get_the_level_one_rows(self):
		# An admin changed the permissions before the contact fields moved to level 1.
		setup_custom_perms(CHURCH)
		frappe.db.delete("Custom DocPerm", {"parent": CHURCH, "permlevel": 1})
		church = frappe.get_doc(
			{
				"doctype": CHURCH,
				"church_name": "Custom Permissions Church",
				"email": "office-custom@example.com",
			}
		).insert()
		account = (
			frappe.get_doc(
				{
					"doctype": "User",
					"email": "custom-permissions-account@example.com",
					"first_name": "Account",
					"send_welcome_email": 0,
					"roles": [{"role": "Missions Church User"}],
				}
			)
			.insert(ignore_permissions=True)
			.name
		)
		add_user_permission(CHURCH, church.name, account)

		execute()

		filters = {"parent": CHURCH, "permlevel": 1}
		self.assertEqual(
			frappe.get_all("Custom DocPerm", filters=filters, fields=FIELDS, order_by="role"),
			frappe.get_all("DocPerm", filters=filters, fields=FIELDS, order_by="role"),
		)
		frappe.set_user(account)
		self.assertEqual(get_church(CHURCH, church.name).email, "office-custom@example.com")

	def test_standard_permissions_stay_standard(self):
		execute()
		self.assertFalse(frappe.db.exists("Custom DocPerm", {"parent": CHURCH}))
