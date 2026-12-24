# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for who answers on the Marketplace, and what an answer does to places, goods, needs and loans."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_marketplace.test_marketplace_records import make_as_user, make_listing
from missionsit.test_tentmaker_scope import make_user

REQUEST = "Mit Marketplace Request"
RESPONSE = "Mit Marketplace Response"
EVENT = "Mit Marketplace Event"
GOOD = "Mit Marketplace Good"
NEED = "Mit Marketplace Need"


def make_event(capacity: int = 3, owner: str = "Administrator") -> str:
	event = make(
		{
			"doctype": EVENT,
			"event_name": "Retreat",
			"status": "Open",
			"start_date": add_days(today(), 30),
			"capacity": capacity,
		}
	)
	event.db_set("owner", owner)
	return event.name


def places(event: str) -> tuple:
	return frappe.db.get_value(EVENT, event, ["places_left", "status"])


def save_as(user: str, doctype: str, name: str, **values):
	"""Save *values* on a record with *user*'s own rights, as the form does."""
	frappe.set_user(user)
	try:
		doc = frappe.get_doc(doctype, name)
		doc.update(values)
		return doc.save()
	finally:
		frappe.set_user("Administrator")


class TestMarketplaceAnswers(IntegrationTestCase):
	def setUp(self):
		self.user, self.missionary = make_missionary(f"answers-{frappe.generate_hash(length=6)}")
		self.provider = make_user(f"answers-{frappe.generate_hash(length=6)}@example.com", "Agency User")

	def tearDown(self):
		frappe.set_user("Administrator")

	def ask(self, **values) -> str:
		return make({"doctype": REQUEST, "missionary": self.missionary, **values}).name

	def test_the_provider_answers_and_the_missionary_cancels(self):
		event = make_event(owner=self.provider)
		asked = self.ask(request_for="Event", event=event, people=2)
		for values in ({"status": "Approved"}, {"status": "Used"}, {"reply": "Yes, come."}):
			with self.subTest(values=values):
				self.assertRaises(frappe.PermissionError, save_as, self.user, REQUEST, asked, **values)
		self.assertRaises(frappe.PermissionError, save_as, self.provider, REQUEST, asked, people=1)
		save_as(self.provider, REQUEST, asked, status="Approved", reply="Come.")
		self.assertEqual(places(event), (1, "Open"))
		self.assertRaises(frappe.ValidationError, save_as, self.user, REQUEST, asked, people=3)
		save_as(self.user, REQUEST, asked, status="Cancelled")
		self.assertEqual(places(event), (3, "Open"))
		frappe.set_user(self.user)
		new = {"doctype": REQUEST, "request_for": "Event", "event": event, "status": "Approved"}
		self.assertRaises(frappe.PermissionError, make_as_user, new)

	def test_the_missionary_records_the_answer_for_a_visitors_listing(self):
		asked = self.ask(request_for="Listing", listing=make_listing("Visitor room", owner="Guest"))
		save_as(self.user, REQUEST, asked, status="Approved", reply="Said yes by phone.")

	def test_places_return_when_a_request_leaves_its_event(self):
		first, second = make_event(), make_event()
		asked = self.ask(request_for="Event", event=first, people=3, status="Approved")
		self.assertEqual(places(first), (0, "Full"))
		doc = frappe.get_doc(REQUEST, asked)
		doc.event = second
		doc.save()
		self.assertEqual((places(first), places(second)), ((3, "Open"), (0, "Full")))
		doc.delete()
		self.assertEqual(places(second), (3, "Open"))

	def test_an_approval_over_the_places_says_so(self):
		event = make_event()
		self.ask(request_for="Event", event=event, people=2, status="Approved")
		frappe.clear_messages()
		self.ask(request_for="Event", event=event, people=5, status="Approved")
		self.assertIn("This is 4 more", str(frappe.get_message_log()))
		# More people on a request that is approved already.
		first = frappe.get_doc(REQUEST, self.ask(request_for="Event", event=make_event(), status="Approved"))
		first.people = 5
		first.save()
		self.assertIn("This is 2 more", str(frappe.get_message_log()))

	def test_an_approved_request_claims_a_single_item(self):
		single = make({"doctype": GOOD, "item_name": "Cot"}).name
		several = make({"doctype": GOOD, "item_name": "Chairs", "quantity": 4}).name
		asked = self.ask(request_for="Good", good=single, status="Approved")
		self.ask(request_for="Good", good=several, status="Approved")

		def status(good):
			return frappe.db.get_value(GOOD, good, "status")

		self.assertEqual((status(single), status(several)), ("Claimed", "Available"))
		frappe.delete_doc(REQUEST, asked)
		self.assertEqual(status(single), "Available")

	def test_a_single_item_goes_to_one_request_only(self):
		single = make({"doctype": GOOD, "item_name": "Answers Stove"}).name
		self.ask(request_for="Good", good=single, status="Approved")
		second = frappe.get_doc(REQUEST, self.ask(request_for="Good", good=single))
		second.status = "Approved"
		self.assertRaisesRegex(frappe.ValidationError, "Answers Stove is not available", second.save)
		# The request that has it can still be saved and marked used.
		first = frappe.get_doc(REQUEST, {"good": single, "status": "Approved"})
		first.status = "Used"
		first.save()

	def test_only_the_missionary_accepts_and_the_need_follows(self):
		need = make({"doctype": NEED, "need_title": "A car", "missionary": self.missionary}).name
		offer = {"doctype": RESPONSE, "need": need, "offered_by": "An agency", "offer": "A car"}
		frappe.set_user(self.provider)
		self.assertRaises(frappe.PermissionError, make_as_user, {**offer, "status": "Accepted"})
		response = make_as_user(offer).name
		frappe.set_user("Administrator")
		self.assertRaises(
			frappe.PermissionError, save_as, self.provider, RESPONSE, response, status="Accepted"
		)

		def status():
			return frappe.db.get_value(NEED, need, "status")

		save_as(self.user, RESPONSE, response, status="Accepted")
		self.assertEqual(status(), "Met")
		# The answer was for this need, so it does not go along to another one.
		other = make({"doctype": NEED, "need_title": "A house", "missionary": self.missionary}).name
		self.assertRaises(frappe.PermissionError, save_as, self.provider, RESPONSE, response, need=other)
		save_as(self.provider, RESPONSE, response, status="Withdrawn")
		self.assertEqual(status(), "Open")
		save_as(self.user, RESPONSE, response, status="Accepted")
		frappe.delete_doc(RESPONSE, response)
		self.assertEqual(status(), "Open")

	def test_the_missionary_only_redeems_a_voucher(self):
		voucher = make(
			{
				"doctype": "Mit Marketplace Voucher",
				"kind": "Groceries",
				"value": 50,
				"code": "AB-1",
				"missionary": self.missionary,
			}
		).name
		for values in ({"value": 5000}, {"code": "ZZ-9"}):
			with self.subTest(values=values):
				self.assertRaises(
					frappe.PermissionError, save_as, self.user, "Mit Marketplace Voucher", voucher, **values
				)
		save_as(self.user, "Mit Marketplace Voucher", voucher, status="Redeemed", notes="Used.")

	def test_a_loan_returned_late_needs_no_lent_on(self):
		loan = make(
			{
				"doctype": "Mit Marketplace Loan",
				"item_name": "Projector",
				"kind": "Equipment",
				"missionary": self.missionary,
				"due_on": add_days(today(), -3),
			}
		).name
		saved = save_as(self.user, "Mit Marketplace Loan", loan, status="Returned")
		self.assertEqual((str(saved.returned_on), saved.out_on), (today(), None))
