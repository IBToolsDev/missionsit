# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for Missionary Team: who reads and manages a team, and how its members are kept."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.mit_directory.doctype.mit_directory_missionary_team.mit_directory_missionary_team import (
	search_team_members,
)

TEAM = "Mit Directory Missionary Team"


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_user(email: str, role: str) -> str:
	return make(
		{
			"doctype": "User",
			"email": email,
			"first_name": email.split("@")[0],
			"send_welcome_email": 0,
			"roles": [{"role": role}],
		}
	).name


def make_missionary(key: str, organization: str) -> tuple[str, str]:
	user = make_user(f"team-{key}@example.com", "Missionary")
	missionary = make(
		{
			"doctype": "Mit Directory Missionaries",
			"missionary_name": f"Team Test {key}",
			"user": user,
			"organization": organization,
		}
	).name
	return user, missionary


class TestMissionaryTeam(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.admin = make_user("team-admin@example.com", "Organization Admin")
		cls.org = make(
			{
				"doctype": "Mit Directory Organizations",
				"organization_name": "Team Agency",
				"admin_user": cls.admin,
			}
		).name
		cls.other_org = make(
			{"doctype": "Mit Directory Organizations", "organization_name": "Team Other"}
		).name
		cls.user_a, cls.a = make_missionary("a", cls.org)
		cls.user_b, cls.b = make_missionary("b", cls.org)
		cls.user_c, cls.c = make_missionary("c", cls.other_org)
		cls.user_d, cls.d = make_missionary("d", cls.org)
		cls.team = make(
			{
				"doctype": TEAM,
				"team_name": "Team Test Field",
				"leader": cls.a,
				"organization": cls.org,
				"members": [{"missionary": cls.b, "joined_on": add_days(today(), -30)}],
			}
		)
		cls.other_team = make(
			{"doctype": TEAM, "team_name": "Team Test Other", "organization": cls.other_org}
		)

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_leader_joins_the_team(self):
		leader = [row for row in self.team.members if row.missionary == self.a]
		self.assertEqual([row.role for row in leader], ["Leader"])
		self.assertEqual(self.team.member_count, 2)

	def test_former_members_are_not_counted(self):
		team = make(
			{
				"doctype": TEAM,
				"team_name": "Team Test Former",
				"organization": self.other_org,
				"members": [
					{"missionary": self.a},
					{
						"missionary": self.b,
						"joined_on": add_days(today(), -90),
						"left_on": add_days(today(), -1),
					},
					{"missionary": self.c, "left_on": add_days(today(), 30)},
				],
			}
		)
		self.assertEqual(team.member_count, 2)
		team.delete(ignore_permissions=True)

	def test_member_is_on_the_team_once(self):
		team = frappe.get_doc(TEAM, self.team.name)
		team.append("members", {"missionary": self.b})
		self.assertRaises(frappe.ValidationError, team.save, ignore_permissions=True)

	def test_member_leaves_after_joining(self):
		team = frappe.get_doc(TEAM, self.team.name)
		member = next(row for row in team.members if row.missionary == self.b)
		member.left_on = add_days(member.joined_on, -1)
		self.assertRaises(frappe.ValidationError, team.save, ignore_permissions=True)

	def test_missionary_reads_only_own_teams(self):
		frappe.set_user(self.user_b)
		self.assertEqual(frappe.get_list(TEAM, pluck="name"), [self.team.name])
		self.assertTrue(frappe.has_permission(TEAM, "read", self.team.name))
		self.assertFalse(frappe.has_permission(TEAM, "write", self.team.name))
		self.assertFalse(frappe.has_permission(TEAM, "read", self.other_team.name))
		frappe.set_user(self.user_c)
		self.assertEqual(frappe.get_list(TEAM, pluck="name"), [])

	def test_organization_admin_manages_own_organizations_teams(self):
		frappe.set_user(self.admin)
		self.assertEqual(frappe.get_list(TEAM, pluck="name"), [self.team.name])
		self.assertTrue(frappe.has_permission(TEAM, "write", self.team.name))
		self.assertFalse(frappe.has_permission(TEAM, "read", self.other_team.name))
		team = frappe.get_doc(
			{"doctype": TEAM, "team_name": "Team Test Elsewhere", "organization": self.other_org}
		)
		self.assertRaises(frappe.PermissionError, team.insert)
		frappe.get_doc({"doctype": TEAM, "team_name": "Team Test New", "organization": self.org}).insert()

	def test_organization_admin_who_is_a_missionary_keeps_their_own_teams(self):
		frappe.get_doc("User", self.user_b).add_roles("Organization Admin")
		self.addCleanup(lambda: frappe.get_doc("User", self.user_b).remove_roles("Organization Admin"))
		frappe.set_user(self.user_b)
		self.addCleanup(frappe.set_user, "Administrator")
		self.assertEqual(frappe.get_list(TEAM, pluck="name"), [self.team.name])
		self.assertTrue(frappe.has_permission(TEAM, "read", self.team.name))
		self.assertFalse(frappe.has_permission(TEAM, "write", self.team.name))

	def search(self, team: str) -> list[str]:
		return [row[0] for row in search_team_members(TEAM, "Team Test", "name", 0, 20, {"team": team})]

	def test_leader_changes_members_of_own_organization(self):
		frappe.set_user(self.user_a)
		self.assertTrue(frappe.has_permission(TEAM, "write", self.team.name))
		self.assertEqual(sorted(self.search(self.team.name)), sorted([self.a, self.b, self.d]))

		team = frappe.get_doc(TEAM, self.team.name)
		team.append("members", {"missionary": self.d})
		team.save()
		self.assertIn("Team Test d", [row.missionary_name for row in team.members])

		team.append("members", {"missionary": self.c})
		self.assertRaises(frappe.PermissionError, team.save)

		team = frappe.get_doc(TEAM, self.team.name)
		team.leader = self.d
		self.assertRaises(frappe.PermissionError, team.save)

	def test_member_cannot_change_the_team(self):
		frappe.set_user(self.user_b)
		self.assertFalse(frappe.has_permission(TEAM, "write", self.team.name))
		self.assertEqual(self.search(self.team.name), [])

	def test_organization_admin_adds_only_own_missionaries(self):
		frappe.set_user(self.admin)
		team = frappe.get_doc(TEAM, self.team.name)
		team.append("members", {"missionary": self.c})
		self.assertRaises(frappe.PermissionError, team.save)
		team = frappe.get_doc(
			{"doctype": TEAM, "team_name": "Team Test Reach", "organization": self.org, "leader": self.c}
		)
		self.assertRaises(frappe.PermissionError, team.insert)
