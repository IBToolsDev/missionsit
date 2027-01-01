# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for missionsit.tentmaker_scope: a Tentmaker reads only their own record and the jobs and skills
under it. Also the patch that moves a missionary's tentmaking work to a Tentmaker record."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.patches import move_tentmaking_to_tentmakers

TENTMAKER = "Mit Directory Tentmakers"
JOB = "Mit Tentmaker Job"
SKILL = "Mit Tentmaker Skills Services"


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


def serve(user: str, missionary: str) -> str:
	"""Put *user* on the staff of an organization, and *missionary* in it. Returns the organization."""
	organization = make(
		{
			"doctype": "Mit Directory Organizations",
			"organization_name": f"Agency of {user}",
			"staff": [{"user": user}],
		}
	).name
	frappe.db.set_value("Mit Directory Missionaries", missionary, "organization", organization)
	return organization


class TestTentmakerScope(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.records = {}
		for key in ("a", "b"):
			user = make_user(f"tent-{key}@example.com", "Tentmaker")
			tentmaker = make({"doctype": TENTMAKER, "tentmaker_name": f"Tent Test {key}", "user": user}).name
			cls.records[key] = {
				"user": user,
				TENTMAKER: tentmaker,
				JOB: make({"doctype": JOB, "job_title": f"Tent Job {key}", "tentmaker": tentmaker}).name,
				SKILL: make(
					{"doctype": SKILL, "skill_name": f"Tent Skill {key}", "tentmaker": tentmaker}
				).name,
			}

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_lists_show_only_own_records(self):
		frappe.set_user(self.records["a"]["user"])
		for doctype in (TENTMAKER, JOB, SKILL):
			self.assertEqual(frappe.get_list(doctype, pluck="name"), [self.records["a"][doctype]], doctype)

	def test_cannot_open_another_tentmakers_records(self):
		frappe.set_user(self.records["a"]["user"])
		for doctype in (TENTMAKER, JOB, SKILL):
			self.assertFalse(frappe.has_permission(doctype, "read", self.records["b"][doctype]), doctype)

	def test_new_work_is_under_own_name(self):
		frappe.set_user(self.records["a"]["user"])
		job = frappe.get_doc({"doctype": JOB, "job_title": "Tent New Job"}).insert()
		skill = frappe.get_doc({"doctype": SKILL, "skill_name": "Tent New Skill"}).insert()
		self.assertEqual((job.tentmaker, skill.tentmaker), (self.records["a"][TENTMAKER],) * 2)
		other = frappe.get_doc(
			{"doctype": JOB, "job_title": "Tent Other", "tentmaker": self.records["b"][TENTMAKER]}
		)
		self.assertRaises(frappe.PermissionError, other.insert)

	def test_tentmaker_keeps_one_record(self):
		frappe.set_user(self.records["a"]["user"])
		second = frappe.get_doc({"doctype": TENTMAKER, "tentmaker_name": "Tent Second"})
		self.assertRaises(frappe.PermissionError, second.insert)
		own = frappe.get_doc(TENTMAKER, self.records["a"][TENTMAKER])
		own.user = self.records["b"]["user"]
		self.assertRaises(frappe.PermissionError, own.save)

	def test_patch_moves_a_missionarys_work(self):
		user = make_user("tent-missionary@example.com", "Missionary")
		missionary = make(
			{"doctype": "Mit Directory Missionaries", "missionary_name": "Tent Test Missionary", "user": user}
		).name
		job = make({"doctype": JOB, "job_title": "Tent Moved Job", "tentmaker": self.records["b"][TENTMAKER]})
		frappe.db.set_value(JOB, job.name, "tentmaker", None)
		if not frappe.db.has_column(JOB, "missionary"):
			self.skipTest("The old missionary column is gone.")
		frappe.db.sql(f"update `tab{JOB}` set `missionary` = %s where name = %s", (missionary, job.name))

		move_tentmaking_to_tentmakers.execute()
		move_tentmaking_to_tentmakers.execute()

		tentmaker = frappe.db.get_value(
			TENTMAKER, {"missionary": missionary}, ["name", "user", "tentmaker_name"]
		)
		self.assertEqual(tentmaker[1:], (user, "Tent Test Missionary"))
		self.assertEqual(frappe.db.get_value(JOB, job.name, "tentmaker"), tentmaker[0])
		self.assertEqual(frappe.db.count(TENTMAKER, {"missionary": missionary}), 1)
		self.assertIn("Tentmaker", frappe.get_roles(user))

	def test_tentmaker_links_only_own_missionary_record(self):
		other = make({"doctype": "Mit Directory Missionaries", "missionary_name": "Tent Test Other"}).name
		frappe.set_user(self.records["a"]["user"])
		own = frappe.get_doc(TENTMAKER, self.records["a"][TENTMAKER])
		own.missionary = other
		self.assertRaises(frappe.PermissionError, own.save)
