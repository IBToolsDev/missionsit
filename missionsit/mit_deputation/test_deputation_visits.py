# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for Church Visits: a missionary's visit is under their own name, and an Organization Admin books
visits for the missionaries of their organization, as on the other Deputation lists."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.mit_deputation.doctype.mit_deputation_meeting_request.mit_deputation_meeting_request import (
	book_visit,
)
from missionsit.mit_deputation.page.deputation.deputation import get_attention, get_home
from missionsit.mit_overview.page.overview.overview import get_coming_up
from missionsit.patches import name_churches_on_deputation_records

VISIT = "Mit Deputation Church Visit"
REQUEST = "Mit Deputation Meeting Request"
TASK = "Mit Correspondence Ministry Task"


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_user(key: str, role: str) -> str:
	return make(
		{
			"doctype": "User",
			"email": f"visit-{key}@example.com",
			"first_name": f"Visit {key}",
			"send_welcome_email": 0,
			"roles": [{"role": role}],
		}
	).name


class TestDeputationVisits(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.user = make_user("missionary", "Missionary")
		cls.admin = make_user("admin", "Organization Admin")
		organization = make(
			{
				"doctype": "Mit Directory Organizations",
				"organization_name": "Visit Agency",
				"admin_user": cls.admin,
			}
		).name
		cls.missionary = make(
			{
				"doctype": "Mit Directory Missionaries",
				"missionary_name": "Visit Missionary",
				"user": cls.user,
				"organization": organization,
			}
		).name
		cls.church = make(
			{
				"doctype": "Mit Directory Church",
				"church_name": "Visit Baptist Church",
				"status": "Active",
				"visibility": "Public",
			}
		).name

	@classmethod
	def tearDownClass(cls):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		super().tearDownClass()

	def test_a_missionarys_visit_is_under_their_own_name(self):
		with self.set_user(self.user):
			visit = frappe.get_doc(
				{"doctype": VISIT, "church": self.church, "visit_date": add_days(today(), 7)}
			).insert()
		self.assertEqual(visit.missionary, self.missionary)

	def test_an_organization_admin_books_and_changes_a_visit(self):
		with self.set_user(self.admin):
			request = frappe.get_doc(
				{"doctype": REQUEST, "church": self.church, "missionary": self.missionary}
			).insert()
			visit = frappe.get_doc(VISIT, book_visit(request.name))
			visit.update({"status": "Completed", "outcome": "Follow-up Needed"}).save()
			self.assertIn(visit.name, frappe.get_list(VISIT, pluck="name"))
		self.assertEqual(visit.missionary, self.missionary)
		self.assertEqual(frappe.db.get_value(TASK, visit.follow_up_task, "missionary"), self.missionary)

	def test_only_a_reader_who_can_create_a_task_is_offered_the_follow_up(self):
		visit = make(
			{
				"doctype": VISIT,
				"church": self.church,
				"missionary": self.missionary,
				"visit_date": add_days(today(), 3),
			}
		)
		for user, offered in ((self.user, True), (self.admin, False)):
			with self.set_user(user):
				coming = [row["action"] for row in get_coming_up() if row["name"] == visit.name]
				home = {section["key"]: section for section in get_home()["sections"]}
				self.assertEqual(coming, ["follow_up"] if offered else [None])
				ahead = [bool(row["action"]) for row in home["ahead"]["rows"] if row["name"] == visit.name]
				self.assertEqual(ahead, [offered])

	def test_a_request_without_a_follow_up_date_is_not_due(self):
		def due() -> int:
			return next(row["count"] for row in get_attention() if row["doctype"] == REQUEST)

		before = due()
		values = {"doctype": REQUEST, "church": self.church, "missionary": self.missionary}
		make(values)
		self.assertEqual(due(), before)
		make({**values, "next_follow_up": today()})
		self.assertEqual(due(), before + 1)

	def test_a_visit_and_its_task_name_the_church(self):
		visit = make(
			{
				"doctype": VISIT,
				"church": self.church,
				"missionary": self.missionary,
				"visit_date": today(),
				"outcome": "Follow-up Needed",
			}
		)
		self.assertEqual(visit.get_title(), "Visit Baptist Church")
		# An offering takes its church from the visit.
		offering = {"doctype": "Mit Deputation Love Offering", "church_visit": visit.name, "amount": 5}
		self.assertEqual(make(offering).get_title(), "Visit Baptist Church")
		task = visit.follow_up_task
		self.assertEqual(frappe.db.get_value(TASK, task, "title"), "Follow up with Visit Baptist Church")

		# As a site stored them before.
		visit.db_set("church_name", None)
		frappe.db.set_value(TASK, task, "title", f"Follow up with {self.church}")
		name_churches_on_deputation_records.execute()
		self.assertEqual(frappe.db.get_value(VISIT, visit.name, "church_name"), "Visit Baptist Church")
		self.assertEqual(frappe.db.get_value(TASK, task, "title"), "Follow up with Visit Baptist Church")

		church = frappe.get_doc("Mit Directory Church", self.church)
		church.church_name = "Visit Bible Church"
		church.save()
		self.assertEqual(frappe.db.get_value(VISIT, visit.name, "church_name"), "Visit Bible Church")
		church.church_name = "Visit Baptist Church"
		church.save()

	def test_a_link_to_these_records_shows_their_name(self):
		for doctype in ("Schedule", "Route Plan", "Presentation", "Material"):
			self.assertTrue(frappe.get_meta(f"Mit Deputation {doctype}").show_title_field_in_link, doctype)
