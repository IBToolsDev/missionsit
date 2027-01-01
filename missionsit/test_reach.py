# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for missionsit.reach: each role reaches the records of its own people, trips or organization, and only a
System Manager reaches every organization."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit import reach

STAFF = (
	"Organization Admin",
	"Finance Manager",
	"Directory Manager",
	"Marketplace Manager",
	"Web Manager",
	"Member Care",
)
MISSIONARY = "Mit Directory Missionaries"
ORGANIZATION = "Mit Directory Organizations"
TRIP = "Mit Trips"
EXPENSE = "Mit Stewardship Expense"
SUPPORTER = "Mit Contacts Supporter"
# One record of each of these is made in each organization: who of its staff reads it, and who changes it.
RECORDS = {
	SUPPORTER: ({"full_name": "Reach Giver"}, {"Finance Manager"}, set()),
	"Mit Contacts Family": ({"contact_name": "Reach Friend"}, {"Organization Admin"}, set()),
	"Mit Stewardship Budget": (
		{"notes": "Reach Budget"},
		{"Organization Admin", "Finance Manager"},
		{"Finance Manager"},
	),
	"Mit Deputation Material": (
		{"material_name": "Reach Slides"},
		{"Organization Admin"},
		{"Organization Admin"},
	),
	"Mit Missionary Health Profile": ({}, {"Member Care"}, {"Member Care"}),
	"Mit Missionary Emergency Plan": ({"title": "Reach Plan"}, set(), set()),
	"Mit Prayer Request": (
		{"request_title": "Reach Request"},
		{"Organization Admin", "Web Manager"},
		{"Organization Admin", "Web Manager"},
	),
	"Mit Marketplace Wish List": (
		{"wish_list_title": "Reach Projector"},
		{"Organization Admin", "Marketplace Manager"},
		{"Organization Admin", "Marketplace Manager"},
	),
	"Mit Directory Access Request": (
		{"request_type": "View Church Profiles"},
		{"Organization Admin", "Directory Manager"},
		{"Organization Admin", "Directory Manager"},
	),
}


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True, ignore_mandatory=True)


def make_user(key: str, *roles: str) -> str:
	return make(
		{
			"doctype": "User",
			"email": f"reach-{key}@example.com",
			"first_name": f"Reach {key}",
			"send_welcome_email": 0,
			"roles": [{"role": role} for role in roles],
		}
	).name


class TestReach(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.staff = {role: make_user(frappe.scrub(role), role) for role in STAFF}
		cls.leader = make_user("leader", "Trip Leader")
		cls.records, cls.people, cls.users, cls.organizations = {}, {}, {}, {}
		for key in ("a", "b"):
			cls.organizations[key] = make(
				{
					"doctype": ORGANIZATION,
					"organization_name": f"Reach Agency {key}",
					"staff": [{"user": user} for user in cls.staff.values()] if key == "a" else [],
				}
			).name
			cls.users[key] = make_user(f"missionary-{key}", "Missionary")
			cls.people[key] = make(
				{
					"doctype": MISSIONARY,
					"missionary_name": f"Reach {key}",
					"user": cls.users[key],
					"organization": cls.organizations[key],
				}
			).name
			own = {"missionary": cls.people[key]}
			cls.records[key] = {
				doctype: make({"doctype": doctype, **fields, **own}).name
				for doctype, (fields, _reads, _changes) in RECORDS.items()
			}
			trip = make(
				{
					"doctype": TRIP,
					"trip_name": f"Reach Trip {key}",
					**own,
					"leaders": [{"user": cls.leader}] if key == "a" else [],
				}
			).name
			cls.records[key][TRIP] = trip
			cls.records[key]["Mit Trips Participant"] = make(
				{"doctype": "Mit Trips Participant", "trip": trip, "full_name": f"Reach Member {key}"}
			).name
			cls.records[key][EXPENSE] = make(
				{"doctype": EXPENSE, "trip": trip, "amount": 5, "category": "Travel", **own}
			).name

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def tearDown(self):
		frappe.set_user("Administrator")

	def may(self, user: str, doctype: str, key: str, ptype: str = "read") -> bool:
		doc = frappe.get_doc(doctype, self.records[key][doctype])
		return bool(frappe.has_permission(doctype, ptype, doc=doc, user=user))

	def lists(self, user: str, doctype: str) -> set[str]:
		"""Which of the two test records *user* finds in the list."""
		frappe.set_user(user)
		names = set(frappe.get_list(doctype, pluck="name", limit_page_length=0))
		frappe.set_user("Administrator")
		return {key for key in ("a", "b") if self.records[key][doctype] in names}

	def test_staff_read_and_change_what_their_role_gives_in_their_organization(self):
		for doctype, (_fields, reads, changes) in RECORDS.items():
			for role, user in self.staff.items():
				with self.subTest(doctype=doctype, role=role):
					self.assertEqual(self.may(user, doctype, "a"), role in reads)
					self.assertEqual(self.may(user, doctype, "a", "write"), role in changes)
					self.assertFalse(self.may(user, doctype, "b"))
					self.assertFalse(self.may(user, doctype, "b", "write"))
					if role in reads:
						self.assertEqual(self.lists(user, doctype), {"a"})

	def test_staff_without_an_organization_see_nobody(self):
		user = make_user("unassigned", *STAFF)
		frappe.set_user(user)
		for doctype in (*(doctype for doctype, row in RECORDS.items() if row[1]), MISSIONARY, TRIP):
			self.assertEqual(frappe.get_list(doctype, pluck="name"), [], doctype)

	def test_every_list_opens_for_every_role(self):
		users = [*self.staff.values(), self.leader, self.users["a"], make_user("tentmaker", "Tentmaker")]
		for user in users:
			frappe.set_user(user)
			for doctype in frappe.get_hooks("permission_query_conditions"):
				if doctype.startswith("Mit ") and frappe.has_permission(doctype, "read"):
					frappe.get_list(doctype, limit_page_length=1)

	def test_system_manager_sees_every_organization(self):
		user = make_user("system", "System Manager")
		for doctype in (*RECORDS, TRIP, EXPENSE):
			self.assertEqual(self.lists(user, doctype), {"a", "b"}, doctype)

	def test_trip_leader_reaches_only_the_trips_they_lead(self):
		for doctype in (TRIP, "Mit Trips Participant", EXPENSE):
			self.assertEqual(self.lists(self.leader, doctype), {"a"}, doctype)
			self.assertTrue(self.may(self.leader, doctype, "a", "write"), doctype)
			self.assertFalse(self.may(self.leader, doctype, "b", "write"), doctype)

	def test_nobody_makes_themselves_a_leader(self):
		frappe.set_user(self.leader)
		trip = frappe.get_doc(TRIP, self.records["b"][TRIP])
		trip.append("leaders", {"user": self.leader})
		self.assertRaises(frappe.PermissionError, trip.save)

	def test_trip_leader_leads_the_trip_they_add(self):
		frappe.set_user(self.leader)
		trip = frappe.get_doc({"doctype": TRIP, "trip_name": "Reach New Trip"}).insert()
		self.assertEqual([row.user for row in trip.leaders], [self.leader])
		trip.description = "<p>Changed</p>"
		trip.save()

	def test_trip_leader_records_expenses_only_for_trips_they_lead(self):
		frappe.set_user(self.leader)

		def record(key):
			fields = {"trip": self.records[key][TRIP], "amount": 3, "category": "Travel"}
			return frappe.get_doc({"doctype": EXPENSE, "expense_date": "2027-01-01", **fields}).insert()

		self.assertEqual(record("a").missionary, self.people["a"])
		self.assertRaises(frappe.PermissionError, record, "b")

	def test_organization_admin_sees_trips_without_passports(self):
		admin = self.staff["Organization Admin"]
		self.assertEqual(self.lists(admin, TRIP), {"a"})
		self.assertTrue(self.may(admin, "Mit Trips Participant", "a", "write"))
		meta = frappe.get_meta("Mit Trips Participant")
		self.assertNotIn(1, meta.get_permlevel_access("read", user=admin))

	def test_a_role_counts_only_for_what_it_gives(self):
		"""A Missionary who is also an Organization Admin keeps the supporters of others out of reach."""
		user = make_user("both", "Missionary", "Organization Admin")
		own = make({"doctype": MISSIONARY, "missionary_name": "Reach Both", "user": user}).name
		frappe.db.set_value(ORGANIZATION, self.organizations["a"], "admin_user", user)
		supporter = make({"doctype": SUPPORTER, "full_name": "Reach Own", "missionary": own}).name
		self.assertEqual(self.lists(user, SUPPORTER), set())
		self.assertTrue(frappe.has_permission(SUPPORTER, "write", doc=supporter, user=user))
		self.assertEqual(self.lists(user, "Mit Contacts Family"), {"a"})
		self.assertFalse(self.may(user, "Mit Contacts Family", "a", "write"))

	def test_staff_write_only_for_their_own_missionaries(self):
		frappe.set_user(self.staff["Organization Admin"])

		def material(key):
			fields = {"material_name": "Reach New", "material_type": "Brochure"}
			doc = {"doctype": "Mit Deputation Material", **fields, "missionary": self.people[key]}
			return frappe.get_doc(doc).insert(ignore_mandatory=True)

		doc = material("a")
		self.assertRaises(frappe.PermissionError, material, "b")
		doc.missionary = self.people["b"]
		self.assertRaises(frappe.PermissionError, doc.save)

	def test_a_gift_names_only_a_supporter_in_reach(self):
		gift = {"doctype": "Mit Stewardship Donation", "amount": 5, "donation_date": "2027-01-01"}
		for user in (self.staff["Finance Manager"], self.users["a"]):
			frappe.set_user(user)
			for key in ("a", "b"):
				doc = frappe.get_doc(
					{**gift, "missionary": self.people["a"], "supporter": self.records[key][SUPPORTER]}
				)
				if key == "a":
					doc.insert()
				else:
					self.assertRaises(frappe.PermissionError, doc.insert)

	def test_a_missionary_does_not_join_the_staff(self):
		frappe.set_user(self.users["a"])
		organization = frappe.get_doc(ORGANIZATION, self.organizations["a"])
		organization.append("staff", {"user": self.users["a"]})
		organization.admin_user = self.users["a"]
		organization.save()
		self.assertNotIn(self.organizations["a"], reach.get_organizations(self.users["a"]))

	def test_staff_handle_what_visitors_send_to_the_office(self):
		message = make(
			{
				"doctype": "Mit Web App Contact Message",
				"sender_name": "Reach Visitor",
				"email": "reach-visitor@example.com",
				"message": "Hello",
			}
		).name
		for user, expected in ((self.staff["Web Manager"], True), (self.users["a"], False)):
			allowed = frappe.has_permission("Mit Web App Contact Message", "write", doc=message, user=user)
			self.assertEqual(bool(allowed), expected, user)

	def test_everyone_asks_for_help_and_the_office_answers(self):
		asker = self.staff["Finance Manager"]
		frappe.set_user(asker)
		request = frappe.get_doc(
			{"doctype": "Mit Configs Help Request", "question": "Reach?", "asked_by": asker}
		).insert()
		for user, expected in (
			(asker, True),
			(self.staff["Web Manager"], True),
			(self.staff["Member Care"], False),
		):
			allowed = frappe.has_permission(request.doctype, "read", doc=request.name, user=user)
			self.assertEqual(bool(allowed), expected, user)

	def test_notices_go_to_the_staff_of_the_missionary(self):
		roles = ("Finance Manager", "Organization Admin")
		expected = {self.staff[role] for role in roles}
		self.assertTrue(expected <= reach.get_staff(self.people["a"], roles))
		self.assertFalse(reach.get_staff(self.people["b"], roles))

	def test_files_follow_the_organization(self):
		files = {
			key: make(
				{
					"doctype": "File",
					"file_name": f"reach-{key}.txt",
					"content": f"Budget {key}",
					"is_private": 1,
					"attached_to_doctype": "Mit Stewardship Budget",
					"attached_to_name": self.records[key]["Mit Stewardship Budget"],
				}
			).name
			for key in ("a", "b")
		}
		user = self.staff["Finance Manager"]
		for key, expected in (("a", True), ("b", False)):
			allowed = frappe.has_permission("File", "read", doc=files[key], user=user)
			self.assertEqual(bool(allowed), expected, key)
