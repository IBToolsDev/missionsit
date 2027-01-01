# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for gifts by card on a gift page: when the page offers them, what a visitor may send, and that a gift
becomes a Donation once, only for what the gateway charged. They run the Payments app's own Stripe code, with
only Stripe's answer made up, so they need that app on the site."""

from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qsl, urlsplit

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import set_request
from frappe.website.serve import get_response

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_stewardship.online_giving import (
	ONLINE_GIFT,
	PAGE,
	SETTINGS,
	is_payments_on,
	record_missed_gifts,
	start_gift,
)
from missionsit.test_tentmaker_scope import serve

DONATION = "Mit Stewardship Donation"
SUPPORTER = "Mit Contacts Supporter"
GATEWAY = "Stripe-Missionsit Test"
GIVER = "online-giver@example.com"


class TestOnlineGiving(IntegrationTestCase):
	def setUp(self):
		if not is_payments_on():
			self.skipTest("The Payments app is not installed on this site.")
		self.addCleanup(frappe.clear_document_cache, SETTINGS, SETTINGS)
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.set_user("Administrator")
		# The Payments app commits after a charge, which would keep the test's records.
		commit = patch.object(frappe.db, "commit")
		commit.start()
		self.addCleanup(commit.stop)
		stripe = frappe.new_doc("Stripe Settings").update(
			{"gateway_name": "Missionsit Test", "publishable_key": "pk_test_x", "secret_key": "sk_test_x"}
		)
		stripe.flags.ignore_mandatory = True  # Without it, the app asks Stripe about the keys.
		stripe.insert()
		self.user, self.missionary = make_missionary("online-giving")
		self.page = make(
			{
				"doctype": PAGE,
				"title": "Online Giving Test",
				"missionary": self.missionary,
				"is_active": 1,
				"currency": "USD",
				"minimum_amount": 5,
			}
		)
		self.switch(1)

	def switch(self, on: int, gateway: str = GATEWAY) -> None:
		settings = frappe.get_doc(SETTINGS)
		settings.update({"take_gifts_online": on, "payment_gateway": gateway})
		settings.save()

	def start(self, amount=25, email: str = GIVER, name: str = "Olive Giver") -> tuple:
		"""Fill in the form as a visitor. Returns the Online Gift, and what the browser takes to the checkout."""
		frappe.set_user("Guest")
		try:
			url = start_gift(self.page.name, name, email, amount)["payment_url"]
		finally:
			frappe.set_user("Administrator")
		data = dict(parse_qsl(urlsplit(url).query))
		return frappe.get_doc(ONLINE_GIFT, data["reference_docname"]), data

	def pay(self, gift, data: dict, is_captured: bool = True) -> dict:
		"""Pay in the checkout as a visitor, with Stripe's answer made up. Returns the app's reply."""
		frappe.set_user("Guest")
		try:
			with patch("stripe.Charge.create") as create:
				create.return_value = SimpleNamespace(captured=is_captured, failure_message="Declined")
				reply = frappe.get_doc("Stripe Settings", "Missionsit Test").create_request(
					{**data, "stripe_token_id": "tok_x"}
				)
			self.cents = create.call_args.kwargs["amount"]
		finally:
			frappe.set_user("Administrator")
		gift.reload()
		return reply

	def donations(self) -> list:
		return frappe.get_all(
			DONATION,
			filters={"missionary": self.missionary},
			fields=[
				"name",
				"amount",
				"currency",
				"supporter",
				"donation_page",
				"payment_method",
				"receipt_sent",
			],
			order_by="creation asc",
		)

	def open(self, query: str = "") -> str:
		frappe.set_user("Guest")
		set_request(method="GET", path=f"/donate/{self.page.slug}")
		self.addCleanup(setattr, frappe.local, "request", None)
		self.addCleanup(setattr, frappe.local, "form_dict", frappe.local.form_dict)
		frappe.local.form_dict = frappe._dict(parse_qsl(query))
		html = get_response().get_data(as_text=True)
		frappe.set_user("Administrator")
		return html

	def test_a_paid_gift_becomes_one_donation(self):
		gift, data = self.start()
		self.assertEqual((gift.status, gift.missionary, self.donations()), ("Pending", self.missionary, []))
		self.assertFalse(frappe.db.exists(SUPPORTER, {"email": GIVER}))
		with patch("frappe.sendmail") as sendmail:
			reply = self.pay(gift, data)
			gift.on_payment_authorized("Completed")
			record_missed_gifts()
		self.assertEqual(self.cents, 2500)
		self.assertEqual([c.kwargs["recipients"] for c in sendmail.call_args_list], [[GIVER]])
		self.assertIn("thanks%3Dpaid", reply["redirect_to"])
		(donation,) = self.donations()
		self.assertEqual((gift.status, gift.donation), ("Paid", donation.name))
		self.assertEqual((donation.amount, donation.currency), (25, "USD"))
		self.assertEqual(
			(donation.donation_page, donation.payment_method, donation.receipt_sent),
			(self.page.name, "Online", 1),
		)
		supporter = frappe.get_doc(SUPPORTER, donation.supporter)
		self.assertEqual((supporter.full_name, supporter.email), ("Olive Giver", GIVER))
		self.assertFalse(supporter.consent_email, "a gift gives no consent to other emails")

		with patch("frappe.sendmail"):
			self.pay(*self.start(email=GIVER.upper()))
		self.assertEqual({row.supporter for row in self.donations()}, {supporter.name})

	def test_a_receipt_that_cannot_go_stays_to_be_sent(self):
		with patch("frappe.sendmail", side_effect=frappe.OutgoingEmailError):
			self.pay(*self.start())
		self.assertEqual([row.receipt_sent for row in self.donations()], [0])

	def test_a_declined_card_records_nothing(self):
		gift, data = self.start()
		reply = self.pay(gift, data, is_captured=False)
		self.assertTrue(reply["redirect_to"].startswith("payment-failed"))
		self.assertEqual((gift.status, self.donations()), ("Pending", []))

	def test_another_amount_waits_for_an_admin(self):
		admin = make(
			{
				"doctype": "User",
				"email": "gift-admin@example.com",
				"first_name": "Gift",
				"roles": [{"role": "Finance Manager"}],
			}
		)
		serve(admin.name, self.missionary)
		for changed in ({"amount": "1"}, {"currency": "MXN"}):
			with self.subTest(changed=changed):
				gift, data = self.start()
				reply = self.pay(gift, {**data, **changed})
				self.assertEqual((gift.status, self.donations()), ("Needs Review", []))
				self.assertIn("thanks%3Dreview", reply["redirect_to"])
				told = {"document_name": gift.name, "for_user": admin.name}
				self.assertTrue(frappe.db.exists("Notification Log", told))

		# A missionary sees their own gift and cannot settle it.
		frappe.set_user(self.user)
		self.assertTrue(frappe.has_permission(ONLINE_GIFT, "read", gift.name))
		self.assertRaises(frappe.PermissionError, gift.record_what_was_charged)
		frappe.set_user(admin.name)
		with patch("frappe.sendmail"):
			gift.record_what_was_charged()
		self.assertRaises(frappe.ValidationError, gift.record_what_was_charged)
		frappe.set_user("Administrator")
		self.assertEqual([(row.amount, row.currency) for row in self.donations()], [(25, "MXN")])

	def test_a_second_payment_of_one_gift_is_not_lost(self):
		gift, data = self.start()
		with patch("frappe.sendmail"):
			self.pay(gift, data)
			first = gift.donation
			self.pay(gift, data)
			self.assertEqual((gift.status, len(self.donations())), ("Needs Review", 1))
			gift.close_review()
		self.assertEqual((gift.status, gift.donation), ("Paid", first))
		gift.record_charge()
		self.assertEqual((gift.status, len(self.donations())), ("Paid", 1))

	def test_a_charge_is_not_lost_when_the_donation_fails(self):
		gift, data = self.start()
		insert = "missionsit.mit_stewardship.doctype.mit_stewardship_donation.mit_stewardship_donation.MitStewardshipDonation.validate"
		with patch(insert, side_effect=ValueError):
			self.pay(gift, data)
		self.assertEqual((gift.status, self.donations()), ("Needs Review", []))
		self.assertFalse(frappe.db.exists(SUPPORTER, {"email": GIVER}))
		with patch("frappe.sendmail"):
			gift.record_what_was_charged()
		self.assertEqual((gift.status, len(self.donations())), ("Paid", 1))

	def test_a_gift_whose_call_back_never_came_is_recorded_daily(self):
		gift, data = self.start()
		unpaid, _data = self.start()
		make(
			{
				"doctype": "Integration Request",
				"integration_request_service": "Stripe",
				"status": "Completed",
				"reference_doctype": ONLINE_GIFT,
				"reference_docname": gift.name,
				"data": frappe.as_json(data),
			}
		)
		with patch("frappe.sendmail"):
			record_missed_gifts()
		gift.reload()
		unpaid.reload()
		self.assertEqual((gift.status, unpaid.status, len(self.donations())), ("Paid", "Pending", 1))

	def test_what_a_visitor_may_send(self):
		for values in (
			{"amount": 0},
			{"amount": -5},
			{"amount": 4},
			{"amount": 19.99},
			{"email": "no-address"},
			{"name": " "},
		):
			with self.subTest(values=values):
				self.assertRaises(frappe.ValidationError, self.start, **values)
		self.page.db_set("is_active", 0)
		self.assertRaises(frappe.ValidationError, self.start)

	def test_the_page_offers_the_form_only_when_it_can_take_gifts(self):
		form = "missionsit-give-form"
		self.assertIn(form, self.open())
		self.assertNotIn(form, self.open("thanks=paid"))
		self.assertIn("Thank you for your gift.", self.open("thanks=paid"))
		self.page.db_set("currency", "JPY")
		self.assertNotIn(form, self.open(), "a currency with no cents")
		self.page.db_set("currency", "USD")
		self.switch(0)
		self.assertNotIn(form, self.open())
		self.assertRaises(frappe.ValidationError, self.start)

	def test_the_settings_take_only_a_gateway_that_works(self):
		make({"doctype": "Payment Gateway", "gateway": "Razorpay", "gateway_settings": "Razorpay Settings"})
		self.assertRaises(frappe.ValidationError, self.switch, 1, "Razorpay")
		with patch(
			"missionsit.mit_configs.doctype.mit_configs_stewardship_settings.mit_configs_stewardship_settings.is_payments_on",
			return_value=False,
		):
			self.assertRaises(frappe.ValidationError, self.switch, 1)
