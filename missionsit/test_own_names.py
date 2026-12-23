# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for missionsit.own_names: a form fills in the Missionary's or Tentmaker's own name, and a user with
the role and no record of their own hears what to do first."""

import frappe
from frappe.model.create_new import get_new_doc
from frappe.tests import IntegrationTestCase

from missionsit.mit_missionary.page.missionary import missionary as missionary_home
from missionsit.mit_tentmaker.page.tentmaker import tentmaker as tentmaker_home
from missionsit.patches import remember_own_names

MISSIONARY = "Mit Directory Missionaries"
TENTMAKER = "Mit Directory Tentmakers"
ACCOUNT = "Mit Stewardship Account"
JOB = "Mit Tentmaker Job"
# What a user with only the role tries to add, by the role: some of these ask for the name, some do not.
FIRST_RECORDS = {
	"Missionary": (
		{"doctype": "Mit Trips", "trip_name": "Own Trip"},
		{"doctype": "Mit Prayer Request", "request_title": "Own Request"},
		{"doctype": "Mit Contacts Supporter", "full_name": "Own Supporter"},
		{"doctype": "Mit Deputation Material", "material_name": "Own Card"},
		{"doctype": ACCOUNT, "account_name": "Own Account"},
	),
	"Tentmaker": ({"doctype": JOB, "job_title": "Own Job"},),
}


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_user(key: str, *roles: str) -> str:
	return make(
		{
			"doctype": "User",
			"email": f"own-{key}@example.com",
			"first_name": f"Own {key}",
			"send_welcome_email": 0,
			"roles": [{"role": role} for role in roles],
		}
	).name


def make_missionary(user: str | None = None) -> str:
	return make({"doctype": MISSIONARY, "missionary_name": "Own Missionary", "user": user}).name


class TestOwnNames(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("own_names")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="own_names")
		frappe.clear_cache()

	def get_filled_in(self, user: str, doctype: str = ACCOUNT, fieldname: str = "missionary") -> str | None:
		"""The name that a new form of *doctype* starts with for *user*."""
		with self.set_user(user):
			return get_new_doc(doctype).get(fieldname)

	def test_a_new_form_starts_with_the_users_own_name(self):
		first, second = make_user("first", "Missionary"), make_user("second", "Missionary")
		missionary = make_missionary(first)
		self.assertEqual(self.get_filled_in(first), missionary)
		self.assertIsNone(self.get_filled_in(second))

		doc = frappe.get_doc(MISSIONARY, missionary)
		doc.user = second
		doc.save()
		self.assertIsNone(self.get_filled_in(first))
		self.assertEqual(self.get_filled_in(second), missionary)

		doc.delete()
		self.assertIsNone(self.get_filled_in(second))

		tentmaker = make_user("tentmaker", "Tentmaker")
		record = make({"doctype": TENTMAKER, "tentmaker_name": "Own Tentmaker", "user": tentmaker}).name
		self.assertEqual(self.get_filled_in(tentmaker, JOB, "tentmaker"), record)

	def test_an_admin_works_under_nobodys_name(self):
		user = make_user("admin", "Missionary", "Organization Admin")
		missionary = make_missionary(user)
		self.assertIsNone(self.get_filled_in(user))

		doc = frappe.get_doc("User", user)
		doc.remove_roles("Organization Admin")
		self.assertEqual(self.get_filled_in(user), missionary)
		doc.add_roles("System Manager")
		self.assertIsNone(self.get_filled_in(user))

	def test_the_patch_gives_an_older_record_its_default(self):
		user = make_user("older", "Missionary")
		missionary = make_missionary(user)
		frappe.defaults.clear_user_default("missionary", user)
		self.assertIsNone(self.get_filled_in(user))
		remember_own_names.execute()
		remember_own_names.execute()
		self.assertEqual(self.get_filled_in(user), missionary)
		self.assertEqual(frappe.db.count("DefaultValue", {"parent": user, "defkey": "missionary"}), 1)

	def test_a_user_without_a_record_hears_what_to_do_first(self):
		for role, records in FIRST_RECORDS.items():
			with self.set_user(make_user(f"new-{frappe.scrub(role)}", role)):
				for values in records:
					with self.assertRaisesRegex(frappe.ValidationError, "Create your own record", msg=values):
						frappe.get_doc(values).insert()
				# A public form sent by a signed-in user still gets through.
				frappe.get_doc(records[0]).insert(ignore_permissions=True, ignore_mandatory=True)

	def test_the_home_leads_a_new_user_to_their_own_record(self):
		for role, home, doctype in (
			("Missionary", missionary_home, MISSIONARY),
			("Tentmaker", tentmaker_home, TENTMAKER),
		):
			with self.set_user(make_user(f"home-{frappe.scrub(role)}", role)):
				start = home.get_home()
				self.assertIn("Create your own record", start["headline"])
				self.assertEqual([action["doctype"] for action in start["actions"]], [doctype])
				title = frappe.get_meta(doctype).title_field
				frappe.get_doc({"doctype": doctype, title: "Own Name"}).insert()
				self.assertNotIn("Create your own record", home.get_home()["headline"])

	def test_a_users_own_record_names_their_own_user(self):
		for role, doctype in (("Missionary", MISSIONARY), ("Tentmaker", TENTMAKER)):
			user = make_user(f"record-{frappe.scrub(role)}", role)
			title = frappe.get_meta(doctype).title_field
			with self.set_user(user):
				doc = frappe.get_doc({"doctype": doctype, title: "Own Name"}).insert()
				self.assertEqual(doc.user, user)
				for values in FIRST_RECORDS[role]:
					self.assertEqual(frappe.get_doc(values).insert().get(role.lower()), doc.name)
