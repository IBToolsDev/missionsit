# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the rename of Church User: where only MissionsIT uses it, it becomes Missions Church User with
its users; where another app uses it too, it stays with its users, and only church accounts get the new
role, or are named when a Role Profile sets their roles."""

import io
import json
import os
import tempfile
from contextlib import redirect_stdout
from unittest.mock import patch

import frappe
from frappe.permissions import add_permission, add_user_permission
from frappe.tests import IntegrationTestCase

from missionsit.patches.rename_church_user_role import (
	NEW,
	OLD,
	execute,
	get_own_doctypes,
	is_used_by_another_app,
)

LISTING = "Mit Marketplace Listing"
CHURCH = "Mit Directory Church"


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


def roles_of(user: str) -> set[str]:
	return set(frappe.get_all("Has Role", filters={"parent": user, "parenttype": "User"}, pluck="role"))


class TestRenameChurchUserRole(IntegrationTestCase):
	"""Each test starts where migrate leaves a site before the patch runs: the doctypes name the new role,
	the old role still holds its users, and the fixtures have not made the new role yet."""

	def setUp(self):
		self.addCleanup(frappe.clear_cache)
		self.addCleanup(frappe.db.rollback)
		frappe.set_user("Administrator")
		if not frappe.db.exists("Role", OLD):
			frappe.get_doc(
				{"doctype": "Role", "role_name": OLD, "desk_access": 0, "home_page": "/door"}
			).insert()
		add_permission(LISTING, OLD)
		self.custom_perm = frappe.db.get_value("Custom DocPerm", {"parent": LISTING, "role": OLD})
		frappe.delete_doc("Role", NEW, force=True, ignore_permissions=True)
		self.account = make_user("rename-account@example.com", OLD)
		self.profile = (
			frappe.get_doc(
				{"doctype": "Role Profile", "role_profile": "Rename Test", "roles": [{"role": OLD}]}
			)
			.insert()
			.name
		)

	def test_renames_the_role_with_its_users_where_no_other_app_uses_it(self):
		execute()
		self.assertFalse(frappe.db.exists("Role", OLD))
		self.assertEqual(frappe.db.get_value("Role", NEW, ["desk_access", "home_page"]), (0, "/door"))
		self.assertEqual(roles_of(self.account), {NEW})
		self.assertEqual(frappe.get_all("Has Role", filters={"parent": self.profile}, pluck="role"), [NEW])
		self.assertEqual(frappe.db.get_value("Custom DocPerm", self.custom_perm, "role"), NEW)

	def test_no_doctype_of_this_app_names_the_old_role(self):
		"""A doctype that names it brings the old role back on each site, with desk access."""
		filters = {"role": OLD, "parent": ["in", get_own_doctypes()]}
		self.assertEqual(frappe.get_all("DocPerm", filters=filters, pluck="parent"), [])

	def use_in_another_app(self):
		# Frappe's Note stands in for a doctype of another app that gives Church User a permission.
		frappe.get_doc(
			{
				"doctype": "DocPerm",
				"parent": "Note",
				"parenttype": "DocType",
				"parentfield": "permissions",
				"role": OLD,
				"read": 1,
			}
		).db_insert()

	def test_keeps_the_role_and_its_members_where_another_app_uses_it(self):
		self.use_in_another_app()
		member = make_user("rename-member@example.com", OLD)
		church = frappe.get_doc({"doctype": CHURCH, "church_name": "Rename Test Church"}).insert().name
		add_user_permission(CHURCH, church, self.account)

		execute()
		self.assertTrue(frappe.db.exists("Role", OLD))
		self.assertEqual(
			frappe.db.get_value("Role", NEW, ["desk_access", "home_page"]), (1, "/desk/marketplace")
		)
		self.assertEqual(roles_of(member), {OLD})
		self.assertEqual(roles_of(self.account), {OLD, NEW})
		self.assertEqual(frappe.get_all("Has Role", filters={"parent": self.profile}, pluck="role"), [OLD])
		self.assertEqual(frappe.db.get_value("Custom DocPerm", self.custom_perm, "role"), NEW)
		self.assertTrue(frappe.db.exists("DocPerm", {"parent": "Note", "role": OLD}))

	def test_names_the_accounts_whose_roles_come_from_a_role_profile(self):
		self.use_in_another_app()
		account = (
			frappe.get_doc(
				{
					"doctype": "User",
					"email": "rename-profiled@example.com",
					"first_name": "rename-profiled",
					"send_welcome_email": 0,
					"role_profiles": [{"role_profile": self.profile}],
				}
			)
			.insert(ignore_permissions=True)
			.name
		)
		church = frappe.get_doc({"doctype": CHURCH, "church_name": "Rename Profile Church"}).insert().name
		add_user_permission(CHURCH, church, account)

		with redirect_stdout(io.StringIO()) as output:
			execute()
		self.assertEqual(roles_of(account), {OLD})
		self.assertIn(account, output.getvalue())

	def test_a_role_fixture_of_another_app_counts_as_use(self):
		own_doctypes = get_own_doctypes()
		self.assertFalse(is_used_by_another_app(own_doctypes))
		app_path = frappe.get_app_path
		with tempfile.TemporaryDirectory() as folder:
			os.mkdir(os.path.join(folder, "fixtures"))
			with open(os.path.join(folder, "fixtures", "role.json"), "w") as fixture:
				json.dump([{"doctype": "Role", "name": OLD, "role_name": OLD}], fixture)
			with (
				patch.object(
					frappe, "get_installed_apps", return_value=["frappe", "missionsit", "other_app"]
				),
				patch.object(
					frappe,
					"get_app_path",
					side_effect=lambda app, *parts: (
						os.path.join(folder, *parts) if app == "other_app" else app_path(app, *parts)
					),
				),
			):
				self.assertTrue(is_used_by_another_app(own_doctypes))
