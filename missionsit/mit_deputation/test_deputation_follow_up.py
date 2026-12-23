# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for what follows a change: a cancelled visit opens its meeting request again, the newest
questionnaire gives the past answers, and a travel log's summary follows the log."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today

from missionsit.mit_deputation.doctype.mit_deputation_meeting_request.mit_deputation_meeting_request import (
	book_visit,
)
from missionsit.mit_deputation.doctype.mit_deputation_questionnaire.mit_deputation_questionnaire import (
	get_past_answers,
)
from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.patches import repair_deputation_records

LOG = "Mit Deputation Log"
REQUEST = "Mit Deputation Meeting Request"
VISIT = "Mit Deputation Church Visit"


class TestDeputationFollowUp(IntegrationTestCase):
	def setUp(self):
		_, self.missionary = make_missionary("follow-up")
		self.church = make({"doctype": "Mit Directory Church", "church_name": "Follow Up Church"}).name

	def tearDown(self):
		frappe.db.rollback()

	def book(self):
		request = make({"doctype": REQUEST, "church": self.church, "missionary": self.missionary})
		return request, frappe.get_doc(VISIT, book_visit(request.name))

	def test_a_cancelled_visit_opens_its_request_again(self):
		request, visit = self.book()
		visit.status = "Cancelled"
		visit.save()
		request.reload()
		self.assertEqual((request.status, request.church_visit), ("Awaiting Reply", None))
		self.assertTrue(request.next_follow_up)
		self.assertNotEqual(book_visit(request.name), visit.name)
		visit.delete()

	def test_patch_opens_the_requests_of_cancelled_visits(self):
		request, visit = self.book()
		visit.db_set("status", "Cancelled")
		repair_deputation_records.execute()
		request.reload()
		self.assertEqual((request.status, request.church_visit), ("Awaiting Reply", None))

	def test_patch_leaves_a_request_that_was_booked_by_hand(self):
		frappe.db.set_value(VISIT, {"status": "Cancelled"}, "status", "Planned")
		values = {"doctype": REQUEST, "church": self.church, "missionary": self.missionary}
		request = make({**values, "status": "Booked"})
		repair_deputation_records.execute()
		self.assertEqual(frappe.db.get_value(REQUEST, request.name, "status"), "Booked")

	def test_past_answers_come_from_the_newest_questionnaire(self):
		def questionnaire(received_on: str, answer: str):
			return make(
				{
					"doctype": "Mit Deputation Questionnaire",
					"questionnaire_title": answer,
					"missionary": self.missionary,
					"church": self.church,
					"received_on": received_on,
					"questions": [{"question": "What do you believe?", "answer": answer}],
				}
			)

		old = questionnaire("2024-01-05", "OLD")
		questionnaire("2026-01-05", "NEW")
		old.save()
		self.assertEqual(get_past_answers(self.missionary), {"what do you believe": "NEW"})

	def test_a_travel_summary_follows_its_log(self):
		values = {"doctype": LOG, "log_type": "Travel", "missionary": self.missionary, "log_date": today()}
		log = make({**values, "expense_type": "Mileage", "from_place": "A", "miles": 10, "mileage_rate": 0.7})
		self.assertEqual(log.summary, "Mileage: A")
		log.update({"to_place": "B", "expense_type": "Fuel"})
		log.save()
		self.assertEqual((log.summary, log.miles, log.mileage_rate), ("Fuel: A to B", 0, 0))
		log.update({"summary": "Fuel for the week", "to_place": "C"})
		log.save()
		self.assertEqual(log.summary, "Fuel for the week")

		log.db_set({"summary": "Mileage: A to None", "to_place": None})
		repair_deputation_records.execute()
		self.assertEqual(frappe.db.get_value(LOG, log.name, "summary"), "Fuel: A")
		log.db_set("summary", "Receipts: None")
		repair_deputation_records.execute()
		self.assertEqual(frappe.db.get_value(LOG, log.name, "summary"), "Receipts: None")
