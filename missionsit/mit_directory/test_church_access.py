# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for who reads which churches: a member who is not a missionary, a church or agency account or
an admin lists only the Active Public churches, never their email, phone, notes, updates or places to
stay, and opens no church. A verification is as closed as the full profile of its church. A missionary
names a church that is Active and Public, or one that they may open. A church or agency account opens the
churches that its User Permissions name. A church that somebody sends in waits for an admin's review."""

import frappe
from frappe.client import get as get_church
from frappe.desk.form.load import get_docinfo
from frappe.desk.search import search_widget
from frappe.permissions import add_user_permission
from frappe.tests import IntegrationTestCase

from missionsit.api.web import submit_churches
from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import (
	is_account,
	reads_only_public,
	search_churches,
)

CHURCH = "Mit Directory Church"
MISSIONARY = "Mit Directory Missionaries"
ORGANIZATION = "Mit Directory Organizations"
SUBMISSION = "Mit Directory Church Submission"
VERIFICATION = "Mit Directory Church Verification"


def make_church(key: str, status: str, visibility: str) -> str:
	return (
		frappe.get_doc(
			{
				"doctype": CHURCH,
				"church_name": f"Access Test {key}",
				"status": status,
				"visibility": visibility,
				"email": f"office-{key}@example.com",
				"phone": "+1 555 0100",
				"website": "https://example.com",
				"public_notes": [{"note": "Ask for the pastor at the side door."}],
				"accommodations": [
					{"accommodation_type": "Room", "contact_name": "Host", "contact_phone": "+1 555 0101"}
				],
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


def make_user(email: str, *roles: str) -> str:
	return (
		frappe.get_doc(
			{
				"doctype": "User",
				"email": email,
				"first_name": email.split("@")[0],
				"send_welcome_email": 0,
				"roles": [{"role": role} for role in roles],
			}
		)
		.insert(ignore_permissions=True)
		.name
	)


class TestChurchAccess(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.open = make_church("open", "Active", "Public")
		cls.private = make_church("private", "Active", "Private")
		cls.unknown = make_church("unknown", "Unknown", "Public")
		cls.closed = make_church("closed", "Closed", "Public")
		cls.churches = [cls.open, cls.private, cls.unknown, cls.closed]
		# A supporter who signs in on the web app, and a desk user of another app.
		cls.members = [
			make_user("access-member@example.com"),
			make_user("access-desk@example.com", "Website Manager"),
		]
		cls.account = make_user("access-account@example.com", "Missions Church User")
		add_user_permission(CHURCH, cls.private, cls.account)
		cls.admin = make_user("access-admin@example.com", "Organization Admin")

	def tearDown(self):
		frappe.set_user("Administrator")

	def listed(self, **kwargs) -> list:
		return frappe.get_list(CHURCH, filters={"name": ["in", self.churches]}, order_by="name", **kwargs)

	def child_values(self, child: str, field: str) -> list:
		rows = frappe.get_list(
			child, parent_doctype=CHURCH, filters={"parent": self.open}, fields=["name", field]
		)
		return [row.get(field) for row in rows]

	def test_members_list_only_the_active_public_churches(self):
		for member in self.members:
			with self.subTest(member=member):
				frappe.set_user(member)
				self.assertEqual(
					self.listed(fields=["name", "website"]),
					[{"name": self.open, "website": "https://example.com"}],
				)

	def test_members_open_no_church(self):
		# The history and timeline of a church show the values of its email, phone, notes and places to stay.
		for member in self.members:
			with self.subTest(member=member):
				frappe.set_user(member)
				for church in self.churches:
					self.assertFalse(frappe.has_permission(CHURCH, "read", church))
				with self.assertRaises(frappe.PermissionError):
					get_church(CHURCH, self.open)
				with self.assertRaises(frappe.PermissionError):
					get_docinfo(doctype=CHURCH, name=self.open)

	def test_the_list_knows_who_opens_no_church(self):
		# mit_directory_church_list.js asks for permission level 1, has_permission for a reading role.
		meta = frappe.get_meta(CHURCH)
		for user in (*self.members, self.account, self.admin):
			with self.subTest(user=user):
				reads_private = 1 in meta.get_permlevel_access("read", user=user)
				self.assertEqual(reads_private, not reads_only_public(user))

	def test_members_never_get_email_phone_or_notes(self):
		for member in self.members:
			with self.subTest(member=member):
				frappe.set_user(member)
				for row in self.listed(fields=["name", "email", "phone"]):
					self.assertNotIn("email", row)
					self.assertNotIn("phone", row)
				with self.assertRaises(frappe.PermissionError):
					frappe.get_list(CHURCH, filters={"email": "office-open@example.com"})
				# The rows of a child table are read on their own too.
				self.assertFalse(any(self.child_values("Mit Directory Church Note", "note")))
				self.assertFalse(
					any(self.child_values("Mit Directory Church Accommodation", "contact_phone"))
				)

	def test_church_accounts_and_admins_still_read_email_and_phone(self):
		frappe.set_user(self.account)
		self.assertEqual(
			self.listed(fields=["name", "email"]),
			[{"name": self.private, "email": "office-private@example.com"}],
		)
		self.assertEqual(get_church(CHURCH, self.private).phone, "+1 555 0100")

		frappe.set_user(self.admin)
		self.assertEqual(len(self.listed(fields=["name", "email"])), len(self.churches))
		self.assertEqual(len(get_church(CHURCH, self.closed).public_notes), 1)
		self.assertEqual(
			self.child_values("Mit Directory Church Accommodation", "contact_phone"), ["+1 555 0101"]
		)

	def test_account_reads_only_the_churches_its_user_permissions_name(self):
		organization = (
			frappe.get_doc({"doctype": ORGANIZATION, "organization_name": "Access Test Agency"})
			.insert(ignore_permissions=True)
			.name
		)
		frappe.db.set_value(CHURCH, self.closed, "organization", organization)
		for role in ("Missions Church User", "Agency User"):
			with self.subTest(role=role):
				account = make_user(f"access-{frappe.scrub(role)}@example.com", role)
				self.assertTrue(is_account(account))
				frappe.set_user(account)
				self.assertEqual(self.listed(), [])
				for church in self.churches:
					self.assertFalse(frappe.has_permission(CHURCH, "read", church))

				frappe.set_user("Administrator")
				add_user_permission(ORGANIZATION, organization, account)
				frappe.set_user(account)
				self.assertEqual(self.listed(pluck="name"), [self.closed])
				for church in self.churches:
					self.assertEqual(frappe.has_permission(CHURCH, "write", church), church == self.closed)
				frappe.set_user("Administrator")

	def test_agency_adds_a_church_only_for_its_own_organization(self):
		organization = (
			frappe.get_doc({"doctype": ORGANIZATION, "organization_name": "Access Test Mission"})
			.insert(ignore_permissions=True)
			.name
		)
		account = make_user("access-adding@example.com", "Agency User")

		def add_church():
			frappe.set_user(account)
			return frappe.get_doc({"doctype": CHURCH, "church_name": "Access Test added"}).insert()

		with self.assertRaises(frappe.PermissionError):
			add_church()
		self.assertIn("only for its own organization", frappe.get_message_log()[-1].message)

		frappe.set_user("Administrator")
		add_user_permission(ORGANIZATION, organization, account)
		church = add_church()
		self.assertEqual(church.organization, organization)
		self.assertTrue(frappe.has_permission(CHURCH, "write", church.name))

	def test_administrator_hears_that_an_account_has_no_church(self):
		account = make_user("access-told@example.com", "Missions Church User")

		def told() -> bool:
			frappe.clear_messages()
			frappe.get_doc("User", account).save()
			return any("sees no churches yet" in message.message for message in frappe.get_message_log())

		self.assertTrue(told())
		add_user_permission(CHURCH, self.open, account)
		self.assertFalse(told())

	def test_verifications_follow_the_church(self):
		missionary = make_user("access-missionary@example.com", "Missionary")
		frappe.get_doc(
			{
				"doctype": "Mit Directory Missionaries",
				"missionary_name": "Access Missionary",
				"user": missionary,
				"sending_church": self.open,
			}
		).insert(ignore_permissions=True)
		verifications = {
			church: frappe.get_doc(
				{
					"doctype": VERIFICATION,
					"church": church,
					"verified_on": "2026-12-01 10:00:00",
					"verified_by": self.admin,
					"outcome": "Confirmed Active",
					"notes": "Met the pastor at his home.",
				}
			)
			.insert(ignore_permissions=True)
			.name
			for church in (self.open, self.private)
		}
		readers = {
			**{member: [] for member in self.members},
			self.account: [self.private],
			missionary: [self.open],
			self.admin: [self.open, self.private],
		}

		for reader, churches in readers.items():
			with self.subTest(reader=reader):
				frappe.set_user(reader)
				filters = {"name": ["in", list(verifications.values())]}
				self.assertEqual(
					frappe.get_list(VERIFICATION, filters=filters, pluck="church", order_by="church"),
					sorted(churches),
				)
				for church, verification in verifications.items():
					self.assertEqual(
						bool(frappe.has_permission(VERIFICATION, "read", verification)), church in churches
					)


class TestNamingAChurch(IntegrationTestCase):
	"""A missionary without access to the directory names their own sending church: one that is Active and
	Public. An administrator sets any other church."""

	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.open = make_church("name-open", "Active", "Public")
		cls.other = make_church("name-other", "Active", "Public")
		cls.closed_to_them = [
			make_church("name-private", "Active", "Private"),
			make_church("name-closed", "Closed", "Public"),
		]
		cls.user = make_user("naming-missionary@example.com", "Missionary")

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def setUp(self):
		frappe.set_user("Administrator")
		frappe.db.savepoint("naming")
		self.record = (
			frappe.get_doc({"doctype": MISSIONARY, "missionary_name": "Naming Missionary", "user": self.user})
			.insert(ignore_permissions=True)
			.name
		)
		frappe.set_user(self.user)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback(save_point="naming")

	def name_church(self, church: str):
		doc = frappe.get_doc(MISSIONARY, self.record)
		doc.sending_church = church
		return doc.save()

	def test_search_offers_the_churches_they_may_name(self):
		query = f"{search_churches.__module__}.search_churches"
		found = search_widget(CHURCH, "Access Test name", query=query, page_length=50)
		self.assertEqual({row[0] for row in found}, {self.open, self.other})
		# A link field also checks the chosen church with this search, by its ID.
		self.assertIn(self.open, [row[0] for row in search_widget(CHURCH, self.open, query=query)])
		self.assertFalse(search_widget(CHURCH, self.closed_to_them[0], query=query))

	def test_missionary_names_a_public_sending_church(self):
		self.assertFalse(frappe.has_permission(CHURCH, "read", self.open))
		self.name_church(self.open)
		self.assertTrue(frappe.has_permission(CHURCH, "read", self.open))
		for church in self.closed_to_them:
			with self.subTest(church=church):
				with self.assertRaisesRegex(frappe.PermissionError, "Ask an administrator to set it"):
					self.name_church(church)
				self.assertFalse(frappe.has_permission(CHURCH, "read", church))

	def test_church_set_by_an_administrator_stays(self):
		private = self.closed_to_them[0]
		frappe.set_user("Administrator")
		self.name_church(private)
		frappe.set_user(self.user)
		doc = frappe.get_doc(MISSIONARY, self.record)
		doc.home_country = "Greece"
		doc.save()
		self.assertEqual(doc.sending_church, private)
		self.assertTrue(frappe.has_permission(CHURCH, "read", private))

	def test_church_plant_names_a_church_that_is_open_already(self):
		def project(church, project_type="Church Plant"):
			return frappe.get_doc(
				{
					"doctype": "Mit Outreach Project",
					"project_name": "Naming project",
					"project_type": project_type,
					"church": church,
				}
			).insert()

		with self.assertRaisesRegex(frappe.PermissionError, "Ask an administrator to set it"):
			project(self.other)
		other_work = project(self.other, "Other")
		other_work.project_type = "Church Plant"
		self.assertRaises(frappe.PermissionError, other_work.save)
		self.assertFalse(frappe.has_permission(CHURCH, "read", self.other))
		self.name_church(self.open)
		self.assertTrue(project(self.open).name)

	def test_route_stops_at_a_church_they_may_name(self):
		route = frappe.get_doc(
			{
				"doctype": "Mit Deputation Route Plan",
				"route_name": "Naming route",
				"start_date": "2027-01-04",
				"stops": [{"church": self.open}],
			}
		).insert()
		route.append("stops", {"church": self.closed_to_them[0]})
		self.assertRaises(frappe.PermissionError, route.save)


class TestChurchSubmission(IntegrationTestCase):
	"""Every church that somebody sends in waits for the review of an admin."""

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDown()

	def submission(self, **values):
		return frappe.get_doc({"doctype": SUBMISSION, "church_name": "Submission Test", **values})

	def test_public_form_makes_a_submission_that_waits(self):
		frappe.set_user("Guest")
		self.assertEqual(
			submit_churches([{"church_name": "Submission Test", "status": "Approved"}]), {"received": 1}
		)
		self.assertFalse(frappe.has_permission(SUBMISSION, "create"))
		status = frappe.db.get_value(SUBMISSION, {"church_name": "Submission Test"}, "status")
		self.assertEqual(status, "Pending Review")
		self.assertFalse(frappe.db.exists(CHURCH, {"church_name": "Submission Test"}))

	def test_missionary_sends_a_church_and_does_not_review_it(self):
		frappe.set_user(make_user("submission-missionary@example.com", "Missionary"))
		for status in ("Approved", "Rejected"):
			with self.subTest(status=status):
				self.assertRaises(frappe.PermissionError, self.submission(status=status).insert)
		self.assertEqual(self.submission().insert().status, "Pending Review")
		self.assertFalse(frappe.db.exists(CHURCH, {"church_name": "Submission Test"}))

	def test_admin_reviews_and_the_record_names_them(self):
		admin = make_user("submission-admin@example.com", "Organization Admin")
		approved, rejected = self.submission().insert(), self.submission().insert()
		frappe.set_user(admin)
		approved.status = "Approved"
		approved.save()
		self.assertEqual(frappe.db.get_value(CHURCH, approved.church, "church_name"), "Submission Test")
		approved.review_notes = "Known to our agency."
		approved.save()
		self.assertEqual(frappe.db.count(CHURCH, {"church_name": "Submission Test"}), 1)
		rejected.status = "Rejected"
		rejected.save()
		for submission in (approved, rejected):
			submission.reload()
			self.assertEqual(submission.reviewed_by, admin)
			self.assertTrue(submission.reviewed_on)
