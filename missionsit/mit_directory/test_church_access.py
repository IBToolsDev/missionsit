# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for who reads which churches: a member who is not a missionary, a church or agency account or
an admin lists only the Active Public churches, never their email, phone, notes, updates or places to
stay, and opens no church. A verification is as closed as the full profile of its church."""

import frappe
from frappe.client import get as get_church
from frappe.desk.form.load import get_docinfo
from frappe.permissions import add_user_permission
from frappe.tests import IntegrationTestCase

CHURCH = "Mit Directory Church"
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
