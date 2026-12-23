# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests of online giving against the installed stripe library: names of parameters, answers and errors."""

from typing import get_args, get_type_hints
from unittest import skipUnless
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.mit_stewardship import online_giving
from missionsit.mit_stewardship.online_giving import CHECKOUT, ONE_TIME, REPEATS, StripeError
from missionsit.mit_stewardship.test_online_giving import ACCOUNT, EMAIL, PAID_AT, FakeStripe

HAS_STRIPE = bool(frappe.get_all("Module Def", {"app_name": "payments"}, limit=1))


@skipUnless(HAS_STRIPE, "The payments app, which brings the stripe library, is not installed.")
class TestStripeLibrary(IntegrationTestCase):
	"""No Stripe account is at hand here, so what the app sends and reads is compared with the library."""

	def assert_known(self, sent, declared, path: str) -> None:
		"""Every key of *sent* is one of the parameters that the library has *declared*, all the way down."""
		if isinstance(sent, list):
			for value in sent:
				self.assert_known(value, declared, path)
		elif isinstance(sent, dict) and (params := find_params(declared)):
			hints = get_type_hints(params)
			self.assertLessEqual(set(sent), set(hints), path)
			for key, value in sent.items():
				self.assert_known(value, hints[key], f"{path}.{key}")

	def test_the_library_knows_what_the_app_sends(self):
		from stripe.checkout import SessionService

		page = frappe._dict(title="Test", slug="test")
		for frequency in (ONE_TIME, *REPEATS):
			checkout = {"doctype": CHECKOUT, "name": "ONLINE-TEST", "email": EMAIL, "frequency": frequency}
			checkout.update({"amount": 25, "currency": "USD"})
			checkout = frappe.get_doc(checkout)
			with patch.object(online_giving.frappe.db, "get_value", return_value=page):
				params = online_giving.get_session_params(checkout)
			self.assert_known(params, SessionService.CreateParams, frequency)
		self.assert_known(online_giving.EXPANDED, SessionService.RetrieveParams, "retrieve")

	def test_the_library_knows_what_the_app_asks_about_a_gift_that_repeats(self):
		from stripe import InvoiceService, SubscriptionService

		stripe = FakeStripe()
		stripe.stored["sub_1"] = frappe._dict(id="sub_1", status="active", current_period_end=PAID_AT)
		stripe.subscriptions.update = MagicMock()
		stripe.invoices.list = MagicMock(return_value=frappe._dict(data=[]))
		gift = MagicMock(
			stripe_account=ACCOUNT, gateway_subscription_id="sub_1", last_payment_on="2026-03-02"
		)
		with (
			patch.object(online_giving, "connect", stripe.connect),
			patch.object(online_giving.frappe, "get_doc", return_value=gift),
		):
			for gift.status in ("Paused", "Active"):
				online_giving.change_subscription(gift)
				params = stripe.subscriptions.update.call_args.kwargs["params"]
				self.assert_known(params, SubscriptionService.UpdateParams, "update")
			online_giving.check_subscription("REC-TEST")
		params = stripe.invoices.list.call_args.kwargs["params"]
		self.assert_known(params, InvoiceService.ListParams, "invoices")

	def test_the_answer_of_the_library_is_read(self):
		from stripe import Invoice
		from stripe.checkout import Session

		intent = {"object": "payment_intent", "id": "pi_1", "status": "succeeded", "created": PAID_AT}
		answer = {"id": "cs_1", "object": "checkout.session", "status": "complete", "payment_intent": intent}
		answer.update({"amount_total": 1099, "currency": "usd", "currency_conversion": None})
		payment = online_giving._read_session(Session.construct_from(answer, None))
		self.assertEqual((payment.reference, payment.amount, payment.currency), ("pi_1", 10.99, "USD"))

		answer["currency_conversion"] = {"amount_total": 5000, "source_currency": "jpy"}
		payment = online_giving._read_session(Session.construct_from(answer, None))
		self.assertEqual((payment.amount, payment.currency), (5000, "JPY"))

		invoice = {"id": "in_1", "object": "invoice", "amount_paid": 2500, "currency": "eur"}
		invoice["status_transitions"] = {"paid_at": PAID_AT}
		payment = online_giving._read_invoice(Invoice.construct_from(invoice, None))
		self.assertEqual((payment.reference, payment.amount, payment.currency), ("in_1", 25, "EUR"))

	def test_no_log_holds_the_key(self):
		import stripe

		key = "sk_test_" + "x" * 24
		with (
			patch.object(online_giving, "_get_secret_key", return_value=key),
			patch.object(frappe, "log_error") as log_error,
		):
			for error in (stripe.APIConnectionError("No answer"), stripe.InvalidRequestError("No", "x")):
				with self.assertRaises(StripeError) as raised, online_giving.connect(ACCOUNT):
					raise error
				self.assertIsNone(raised.exception.code)
				try:
					raise raised.exception
				except StripeError:
					online_giving.log_failure("ONLINE-TEST")
		self.assertEqual(log_error.call_count, 2)
		self.assertNotIn(key, str(log_error.call_args_list))


def find_params(declared):
	"""The parameters inside a type like List[Params] or Literal[""] | Params."""
	if hasattr(declared, "__required_keys__"):
		return declared
	return next(filter(None, map(find_params, get_args(declared))), None)
