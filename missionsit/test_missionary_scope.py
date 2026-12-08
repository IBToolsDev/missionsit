# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for missionsit.missionary_scope: a Missionary reads only their own records, and church data
stays shared."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.ai import flow_switch


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_missionary(key: str) -> tuple[str, str, str]:
	user = f"scope-{key}@example.com"
	make(
		{
			"doctype": "User",
			"email": user,
			"first_name": f"Scope {key}",
			"send_welcome_email": 0,
			"roles": [{"role": "Missionary"}, {"role": "Flow User"}],
		}
	)
	organization = make(
		{"doctype": "Mit Contacts Organization", "organization_name": f"Scope Agency {key}"}
	).name
	missionary = make(
		{
			"doctype": "Mit Contacts Missionary",
			"missionary_name": f"Scope Test {key}",
			"user": user,
			"organization": organization,
		}
	).name
	return user, missionary, organization


class TestMissionaryScope(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.user_a, cls.a, org_a = make_missionary("a")
		cls.user_b, cls.b, org_b = make_missionary("b")
		organizations = {"a": org_a, "b": org_b}
		cls.records = {"a": {}, "b": {}}
		for key, missionary in (("a", cls.a), ("b", cls.b)):
			trip = make({"doctype": "Mit Trips", "trip_name": f"Scope Trip {key}", "missionary": missionary})
			supporter, referrer = (
				make(
					{
						"doctype": "Mit Contacts Supporter",
						"full_name": f"Scope {who} {key}",
						"missionary": missionary,
					}
				)
				for who in ("Supporter", "Referrer")
			)
			cls.records[key] = {
				"Mit Contacts Organization": organizations[key],
				"Mit Trips": trip.name,
				"Mit Trips Application": make(
					{
						"doctype": "Mit Trips Application",
						"trip": trip.name,
						"applicant_name": f"Applicant {key}",
						"email": f"applicant-{key}@example.com",
					}
				).name,
				"Mit Trips Participant": make(
					{"doctype": "Mit Trips Participant", "trip": trip.name, "full_name": f"Participant {key}"}
				).name,
				"Mit Stewardship Fund": make(
					{
						"doctype": "Mit Stewardship Fund",
						"fund_name": f"Scope Fund {key}",
						"missionary": missionary,
					}
				).name,
				"Mit Contacts Supporter Group": make(
					{
						"doctype": "Mit Contacts Supporter Group",
						"group_name": f"Scope Group {key}",
						"missionary": missionary,
					}
				).name,
				"Mit Contacts Supporter Referral": make(
					{
						"doctype": "Mit Contacts Supporter Referral",
						"supporter": supporter.name,
						"referred_by": referrer.name,
					}
				).name,
			}
		cls.shared_fund = make({"doctype": "Mit Stewardship Fund", "fund_name": "Scope Shared Fund"}).name

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_lists_show_only_own_records(self):
		frappe.set_user(self.user_a)
		for doctype, own in self.records["a"].items():
			names = set(frappe.get_list(doctype, pluck="name", limit_page_length=0))
			self.assertIn(own, names, doctype)
			self.assertNotIn(self.records["b"][doctype], names, doctype)

	def test_cannot_open_another_missionarys_record(self):
		for doctype, other in self.records["b"].items():
			doc = frappe.get_doc(doctype, other)
			self.assertFalse(frappe.has_permission(doctype, "read", doc=doc, user=self.user_a), doctype)
			own = frappe.get_doc(doctype, self.records["a"][doctype])
			self.assertTrue(frappe.has_permission(doctype, "read", doc=own, user=self.user_a), doctype)

	def test_shared_fund_is_read_only(self):
		frappe.set_user(self.user_a)
		self.assertIn(
			self.shared_fund, frappe.get_list("Mit Stewardship Fund", pluck="name", limit_page_length=0)
		)
		fund = frappe.get_doc("Mit Stewardship Fund", self.shared_fund)
		self.assertTrue(frappe.has_permission("Mit Stewardship Fund", "read", doc=fund, user=self.user_a))
		self.assertFalse(frappe.has_permission("Mit Stewardship Fund", "write", doc=fund, user=self.user_a))

	def test_admin_sees_everything(self):
		for doctype in self.records["a"]:
			names = set(frappe.get_list(doctype, pluck="name", limit_page_length=0))
			self.assertTrue({self.records["a"][doctype], self.records["b"][doctype]} <= names, doctype)

	def test_agent_memory_stays_per_user_on_missionary_agents(self):
		if not frappe.db.exists("DocType", "Flow Agent Memory"):
			self.skipTest("This Frappe has no Flow.")
		memory = frappe.get_doc(
			{"doctype": "Flow Agent Memory", "scope": "Agent", "source": "Agent", "agent": "x"}
		)
		flow_switch.keep_memory_per_user(memory)
		self.assertEqual((memory.scope, memory.user), ("User", "Administrator"))

		manual = frappe.get_doc(
			{"doctype": "Flow Agent Memory", "scope": "Agent", "source": "Manual", "agent": "x"}
		)
		flow_switch.keep_memory_per_user(manual)
		self.assertEqual(manual.scope, "Agent")

	def test_campaign_cannot_use_another_missionarys_group(self):
		other_group = self.records["b"]["Mit Contacts Supporter Group"]
		frappe.set_user(self.user_a)
		campaign = frappe.get_doc(
			{
				"doctype": "Mit Correspondence Email Campaign",
				"title": "Scope Campaign",
				"missionary": self.a,
				"supporter_group": other_group,
			}
		)
		with self.assertRaises(frappe.PermissionError):
			campaign.insert()

		campaign.supporter_group = self.records["a"]["Mit Contacts Supporter Group"]
		campaign.insert()

	def test_missionary_creates_records_under_own_name(self):
		frappe.set_user(self.user_a)
		for doctype, field in (
			("Mit Trips", "trip_name"),
			("Mit Web App Campaign", "campaign_name"),
			("Mit Contacts Supporter Group", "group_name"),
			("Mit Correspondence Email Campaign", "title"),
			("Mit Stewardship Fund", "fund_name"),
		):
			doc = frappe.get_doc({"doctype": doctype, field: f"Scope New {doctype}"}).insert()
			self.assertEqual(doc.missionary, self.a, doctype)

	def test_cannot_create_under_another_missionarys_name(self):
		frappe.set_user(self.user_a)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc(
				{"doctype": "Mit Trips", "trip_name": "Scope Other", "missionary": self.b}
			).insert()
