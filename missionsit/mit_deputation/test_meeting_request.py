# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests that a Meeting Request opens again when its booked visit is cancelled, so it can be booked again, and
that a visit's follow-up task names the church."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

from missionsit.mit_deputation.doctype.mit_deputation_meeting_request.mit_deputation_meeting_request import (
	book_visit,
)
from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.patches import name_church_in_follow_up_tasks, reopen_requests_of_cancelled_visits

REQUEST = "Mit Deputation Meeting Request"
VISIT = "Mit Deputation Church Visit"


class TestMeetingRequest(IntegrationTestCase):
	def setUp(self):
		self.user, missionary = make_missionary("request")
		church = make({"doctype": "Mit Directory Church", "church_name": "Request Test Church"}).name
		self.request = make({"doctype": REQUEST, "church": church, "missionary": missionary}).name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def shown(self) -> tuple:
		return frappe.db.get_value(REQUEST, self.request, ["status", "church_visit", "next_follow_up"])

	def test_a_cancelled_visit_opens_its_request_for_another(self):
		frappe.set_user(self.user)
		visit = book_visit(self.request)
		self.assertEqual(self.shown(), ("Booked", visit, None))
		self.assertEqual(book_visit(self.request), visit)

		doc = frappe.get_doc(VISIT, visit)
		doc.status = "Cancelled"
		doc.save()
		self.assertEqual(self.shown(), ("Awaiting Reply", None, getdate(add_days(today(), 7))))

		again = book_visit(self.request)
		self.assertNotEqual(again, visit)
		self.assertEqual(self.shown(), ("Booked", again, None))

	def test_a_church_that_declined_stays_declined(self):
		visit = book_visit(self.request)
		request = frappe.get_doc(REQUEST, self.request)
		request.status = "Declined"
		request.save()
		doc = frappe.get_doc(VISIT, visit)
		doc.status = "Cancelled"
		doc.save()
		self.assertEqual(self.shown(), ("Declined", None, None))

	def test_patch_opens_requests_of_visits_cancelled_before(self):
		visit = book_visit(self.request)
		frappe.db.set_value(VISIT, visit, "status", "Cancelled")
		reopen_requests_of_cancelled_visits.execute()
		self.assertEqual(self.shown()[:2], ("Awaiting Reply", None))

	def test_a_follow_up_task_names_the_church(self):
		visit = frappe.get_doc(VISIT, book_visit(self.request))
		visit.outcome = "Follow-up Needed"
		visit.save()
		task = "Mit Correspondence Ministry Task"
		self.assertEqual(
			frappe.db.get_value(task, visit.follow_up_task, "title"), "Follow up with Request Test Church"
		)
		frappe.db.set_value(task, visit.follow_up_task, "title", f"Follow up with {visit.church}")
		name_church_in_follow_up_tasks.execute()
		self.assertEqual(
			frappe.db.get_value(task, visit.follow_up_task, "title"), "Follow up with Request Test Church"
		)
