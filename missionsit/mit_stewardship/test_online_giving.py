# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for gifts by card. A small stand-in answers for Stripe, so they need no account and no network."""

from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_to_date, now_datetime

from missionsit.api.giving import start_checkout
from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_stewardship import online_giving
from missionsit.mit_stewardship.doctype.mit_stewardship_fund.mit_stewardship_fund import FUND
from missionsit.mit_stewardship.online_giving import (
	CAMPAIGN,
	CHECKOUT,
	DONATION,
	GIFT_PAGE,
	StripeError,
	check_checkout,
	check_open_checkouts,
	delete_unpaid_checkouts,
)

SETTINGS = "Mit Configs Web App Settings"
SUPPORTER = "Mit Contacts Supporter"
ACCOUNT = "Test account"
EMAIL = "lydia-online@example.com"
# 2026-03-02 12:00 UTC: the same day in nearly every time zone.
PAID_AT = 1772452800
MONTH = 30 * 24 * 60 * 60


class FakeStripe:
	"""As much of Stripe as the app uses. It keeps what was sent to it, and a test says what it answers."""

	def __init__(self):
		self.sent = []
		self.stored = {}
		self.error = None
		self.while_asked = None
		sessions = SimpleNamespace(create=self.create_session, retrieve=self.retrieve)
		self.checkout = SimpleNamespace(sessions=sessions)
		self.subscriptions = SimpleNamespace(retrieve=self.retrieve, update=self.update, cancel=self.cancel)
		self.invoices = SimpleNamespace(list=self.list_invoices)

	@contextmanager
	def connect(self, account: str):
		if self.error:
			raise self.error
		yield self

	def create_session(self, params: dict):
		self.sent.append(params)
		price = params["line_items"][0]["price_data"]
		session = frappe._dict(
			id=f"cs_test_{frappe.generate_hash(length=10)}",
			url="https://checkout.stripe.com/c/pay/test",
			status="open",
			payment_status="unpaid",
			amount_total=price["unit_amount"],
			currency=price["currency"],
		)
		self.stored[session.id] = session
		return session

	def retrieve(self, name: str, params: dict | None = None):
		if self.while_asked:
			meanwhile, self.while_asked = self.while_asked, None
			meanwhile()
		if name not in self.stored:
			raise StripeError("No such record", "resource_missing")
		return self.stored[name]

	def update(self, name: str, params: dict) -> None:
		self.stored[name].update(params)

	def cancel(self, name: str) -> None:
		self.stored[name].status = "canceled"

	def list_invoices(self, params: dict):
		invoices = [
			record for record in self.stored.values() if record.subscription == params["subscription"]
		]
		return frappe._dict(data=invoices[::-1])

	def pay(self, checkout, **values) -> None:
		"""The giver of *checkout* pays on Stripe's page."""
		session = self.stored[checkout.session_id]
		session.update({"status": "complete", "payment_status": "paid"})
		if checkout.frequency == "One-time":
			intent = {"id": f"pi_{checkout.name}", "status": "succeeded", "created": PAID_AT}
			session.payment_intent = frappe._dict(intent)
		else:
			subscription = frappe._dict(id=f"sub_{checkout.name}", status="active")
			self.stored[subscription.id] = session.subscription = subscription
			session.invoice = self.charge(subscription, 0, session.amount_total, session.currency)
		session.update(values)

	def charge(self, subscription, months: int, amount: int, currency: str = "usd"):
		"""Stripe takes the payment of a *subscription* that is due so many *months* after the first."""
		paid_at = PAID_AT + months * MONTH
		subscription.current_period_end = paid_at + MONTH
		invoice = {"id": f"in_{subscription.id}_{months}", "subscription": subscription.id}
		invoice.update({"amount_paid": amount, "currency": currency})
		invoice["status_transitions"] = frappe._dict(paid_at=paid_at)
		self.stored[invoice["id"]] = frappe._dict(invoice)
		return self.stored[invoice["id"]]


class OnlineGivingTestCase(IntegrationTestCase):
	"""A gift page of one missionary, on a site where online giving works."""

	def setUp(self):
		self.user, self.missionary = make_missionary("online-giving")
		self.page = self.make_page("Online giving test")
		frappe.db.set_single_value(SETTINGS, "enable_donations", 1)
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		# The jobs ask about every checkout of the site.
		frappe.db.delete(CHECKOUT)
		self.stripe = FakeStripe()
		self.enterContext(patch.object(online_giving, "connect", self.stripe.connect))
		self.account = self.enterContext(
			patch.object(online_giving, "get_stripe_account", return_value=ACCOUNT)
		)
		self.commit = self.enterContext(patch.object(frappe.db, "commit"))
		self.log = self.enterContext(patch.object(online_giving, "log_failure"))

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def make_page(self, title: str, **values):
		page = {"doctype": GIFT_PAGE, "title": title, "missionary": self.missionary, "currency": "USD"}
		return make({**page, **values})

	def make_campaign(self, missionary: str, **values):
		campaign = {"doctype": CAMPAIGN, "campaign_name": "A roof for the school", "status": "Active"}
		return make({**campaign, "missionary": missionary, "start_date": frappe.utils.today(), **values})

	def start(self, page=None, **values) -> dict:
		"""A visitor sends the form of the gift page."""
		form = {"giver_name": "Lydia Purple", "email": EMAIL, "amount": "25"}
		frappe.set_user("Guest")
		try:
			return start_checkout(donation_page=(page or self.page).name, **{**form, **values})
		finally:
			frappe.set_user("Administrator")

	def start_and_get(self, page=None, **values):
		self.start(page, **values)
		return frappe.get_last_doc(CHECKOUT)

	def get_gifts(self, **filters) -> list:
		fields = ["name", "amount", "currency", "supporter", "reference", "campaign", "donation_page", "fund"]
		fields += ["donation_date", "payment_method", "missionary", "is_recurring", "recurring_donation"]
		return frappe.get_all(
			DONATION, {"missionary": self.missionary, **filters}, fields, order_by="creation asc"
		)

	def assert_refused(self, message: str, page=None, **values) -> None:
		with self.assertRaisesRegex(frappe.ValidationError, message):
			self.start(page, **values)
		self.assertEqual(self.stripe.sent, [])


class TestStartCheckout(OnlineGivingTestCase):
	def test_a_giver_goes_to_the_payment_page(self):
		self.assertEqual(
			self.start(amount="10.99"), {"payment_url": "https://checkout.stripe.com/c/pay/test"}
		)
		(sent,) = self.stripe.sent
		self.assertEqual(sent["mode"], "payment")
		price = sent["line_items"][0]["price_data"]
		self.assertEqual((price["unit_amount"], price["currency"]), (1099, "usd"))
		self.assertEqual(sent["customer_email"], EMAIL)
		self.assertIn(f"/donate/{self.page.slug}?session_id={{CHECKOUT_SESSION_ID}}", sent["success_url"])

		checkout = frappe.get_last_doc(CHECKOUT)
		self.assertEqual((checkout.status, checkout.missionary), ("Started", self.missionary))
		self.assertEqual(checkout.stripe_account, ACCOUNT)

	def test_givers_do_not_wait_for_each_other(self):
		"""The next number of a series is locked until the request ends, which is after Stripe has answered."""
		with patch("frappe.model.naming.getseries") as getseries:
			self.start()
		getseries.assert_not_called()

	def test_who_does_not_pay_leaves_no_supporter_and_no_gift(self):
		checkout = self.start_and_get()
		self.assertEqual(check_checkout(checkout.name), "open")
		self.assertFalse(frappe.db.exists(SUPPORTER, {"email": EMAIL}))
		self.assertEqual(self.get_gifts(), [])

	def test_amounts_are_counted_as_stripe_counts_them(self):
		counted = {
			("USD", 1.15): 115,
			("JPY", 11): 11,
			("UGX", 11): 1100,
			("ISK", 11): 1100,
			("KWD", 1.5): 1500,
		}
		for (currency, amount), units in counted.items():
			with self.subTest(currency):
				self.assertEqual(online_giving.to_units(amount, currency), units)
				self.assertEqual(online_giving.from_units(units, currency), amount)
		self.assertEqual(online_giving.to_units(10.4, "UGX"), 1000)

	def test_a_page_keeps_its_smallest_gift(self):
		page = self.make_page("Smallest gift", minimum_amount=10)
		self.assert_refused("The smallest gift on this page is", page, amount="9.99")
		self.start(page, amount="10")
		self.assertEqual(len(self.stripe.sent), 1)

	def test_an_amount_that_is_none_is_refused(self):
		for amount in ("", "0", "-5", "abc", "nan", "inf", None):
			with self.subTest(amount):
				self.assert_refused("Enter the amount", amount=amount)
		self.assert_refused(
			"The smallest gift on this page is", self.make_page("Yen", currency="JPY"), amount="0.4"
		)

	def test_a_giver_says_who_they_are(self):
		for field in ("giver_name", "email"):
			with self.subTest(field), self.assertRaises(frappe.ValidationError):
				self.start(**{field: " "})
		self.assert_refused("Add your name", giver_name="<Lydia>")
		with self.assertRaises(frappe.ValidationError):
			self.start(email="not an address")
		self.assertEqual(self.stripe.sent, [])

	def test_no_payment_page_opens_while_giving_is_closed(self):
		self.account.return_value = None
		self.assert_refused("not set up yet")
		self.account.return_value = ACCOUNT
		frappe.db.set_single_value(SETTINGS, "enable_donations", 0)
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		self.assert_refused("paused for now")

	def test_a_page_that_is_closed_takes_no_gifts(self):
		self.page.db_set("is_active", 0)
		self.assert_refused("This gift page is not active")
		with self.assertRaisesRegex(frappe.ValidationError, "This gift page is not active"):
			start_checkout("No such page", "Lydia Purple", EMAIL, 25)

	def test_a_blocked_sender_and_a_robot_open_no_payment_page(self):
		make({"doctype": "Mit Web App Blocked Sender", "sender": EMAIL})
		self.assertEqual(self.start(), {"payment_url": None})
		self.assertEqual(self.start(email="robot@example.com", website_url="x"), {"payment_url": None})
		self.assertEqual(self.stripe.sent, [])

	def test_a_giver_reads_a_plain_sentence_when_stripe_fails(self):
		self.stripe.error = StripeError("AuthenticationError: Invalid API Key provided")
		with self.assertRaisesRegex(frappe.ValidationError, "^The payment page could not be opened"):
			self.start()
		self.log.assert_called_once()

		self.log.reset_mock()
		for code, message in {"amount_too_small": "too small", "amount_too_large": "too large"}.items():
			self.stripe.error = StripeError("InvalidRequestError", code)
			with self.subTest(code), self.assertRaisesRegex(frappe.ValidationError, message):
				self.start()
		self.log.assert_not_called()

	def test_only_an_active_campaign_of_the_missionary_gets_the_gift(self):
		campaign = self.make_campaign(self.missionary)
		self.assertEqual(self.start_and_get(campaign=campaign.name).campaign, campaign.name)
		product = self.stripe.sent[0]["line_items"][0]["price_data"]["product_data"]
		self.assertEqual(product["name"], "A roof for the school")

		other = self.make_campaign(make_missionary("online-giving-other")[1])
		closed = self.make_campaign(self.missionary, campaign_name="Closed", status="Completed")
		for name in (other.name, closed.name, "No such campaign"):
			with self.subTest(name):
				self.assertFalse(self.start_and_get(campaign=name).campaign)


class TestPayment(OnlineGivingTestCase):
	def test_a_payment_becomes_a_gift(self):
		campaign = self.make_campaign(self.missionary)
		fund = make({"doctype": FUND, "fund_name": "Roof", "missionary": self.missionary})
		page = self.make_page("Page with a fund", fund=fund.name)
		checkout = self.start_and_get(page, campaign=campaign.name)
		self.stripe.pay(checkout)
		frappe.set_user("Guest")
		self.assertEqual(check_checkout(checkout.name), "paid")
		frappe.set_user("Administrator")

		(gift,) = self.get_gifts()
		self.assertEqual((gift.amount, gift.currency, gift.payment_method), (25, "USD", "Online"))
		self.assertEqual(
			(gift.donation_page, gift.campaign, gift.fund), (page.name, campaign.name, fund.name)
		)
		self.assertEqual(gift.reference, f"pi_{checkout.name}")
		self.assertEqual(str(gift.donation_date), "2026-03-02")
		supporter = frappe.get_doc(SUPPORTER, gift.supporter)
		self.assertEqual((supporter.full_name, supporter.email), ("Lydia Purple", EMAIL))
		self.assertEqual(supporter.missionary, self.missionary)
		checkout.reload()
		self.assertEqual((checkout.status, checkout.donation), ("Paid", gift.name))

	def test_a_payment_is_recorded_once(self):
		"""The giver comes back, loads the page again, and the hourly job asks at the same moment."""
		checkout = self.start_and_get()
		self.stripe.pay(checkout)
		self.stripe.while_asked = lambda: check_checkout(checkout.name)
		self.assertEqual(check_checkout(checkout.name), "paid")
		self.assertEqual(check_checkout(checkout.name), "paid")
		check_open_checkouts()
		self.assertEqual(len(self.get_gifts()), 1)

	def test_what_was_paid_counts_and_not_what_was_asked(self):
		checkout = self.start_and_get(amount="25")
		self.stripe.pay(checkout, amount_total=4000, currency="eur")
		check_checkout(checkout.name)
		(gift,) = self.get_gifts()
		self.assertEqual((gift.amount, gift.currency), (40, "EUR"))
		checkout.reload()
		self.assertEqual((checkout.amount, checkout.currency), (40, "EUR"))

	def test_a_gift_paid_in_another_currency_is_kept_in_the_one_of_the_page(self):
		checkout = self.start_and_get(amount="25")
		converted = frappe._dict(amount_total=2500, source_currency="usd")
		self.stripe.pay(checkout, amount_total=2310, currency="eur", currency_conversion=converted)
		check_checkout(checkout.name)
		self.assertEqual([(gift.amount, gift.currency) for gift in self.get_gifts()], [(25, "USD")])

	def test_a_currency_without_cents_keeps_its_amount(self):
		checkout = self.start_and_get(self.make_page("Yen", currency="JPY"), amount="5000")
		self.assertEqual(self.stripe.sent[0]["line_items"][0]["price_data"]["unit_amount"], 5000)
		self.stripe.pay(checkout)
		check_checkout(checkout.name)
		self.assertEqual([(gift.amount, gift.currency) for gift in self.get_gifts()], [(5000, "JPY")])

	def test_a_known_supporter_keeps_their_record(self):
		couple = {"doctype": SUPPORTER, "missionary": self.missionary, "email": EMAIL}
		make({**couple, "full_name": "Simon Purple"})
		lydia = make({**couple, "full_name": "Lydia Purple"})
		checkout = self.start_and_get(giver_name="lydia purple", email=EMAIL.upper())
		self.stripe.pay(checkout)
		check_checkout(checkout.name)
		self.assertEqual([gift.supporter for gift in self.get_gifts()], [lydia.name])

	def test_the_supporter_of_another_missionary_is_left_alone(self):
		other = make_missionary("online-giving-other")[1]
		theirs = make(
			{"doctype": SUPPORTER, "missionary": other, "email": EMAIL, "full_name": "Lydia Purple"}
		)
		checkout = self.start_and_get()
		self.stripe.pay(checkout)
		check_checkout(checkout.name)
		self.assertNotEqual(self.get_gifts()[0].supporter, theirs.name)

	def test_a_bank_that_takes_its_time(self):
		checkout = self.start_and_get()
		intent = frappe._dict(id="pi_slow", status="processing", created=PAID_AT)
		self.stripe.pay(checkout, payment_status="unpaid", payment_intent=intent)
		self.assertEqual(check_checkout(checkout.name), "waiting")
		self.assertEqual(self.get_gifts(), [])
		intent.status = "requires_payment_method"
		self.assertEqual(check_checkout(checkout.name), "expired")
		self.assertEqual(self.get_gifts(), [])

	def test_the_name_of_a_giver_does_not_lose_the_gift(self):
		names = {
			"x" * 140: "x" * 140,
			"<b>Lydia</b> Purple": "Lydia Purple",
			"Tom & Jane <3": "Tom & Jane <3",
		}
		for typed, kept in names.items():
			with self.subTest(typed):
				checkout = self.start_and_get(giver_name=typed, email=f"{len(typed)}@example.com")
				self.stripe.pay(checkout)
				self.assertEqual(check_checkout(checkout.name), "paid")
				supporter = self.get_gifts()[-1].supporter
				self.assertEqual(frappe.db.get_value(SUPPORTER, supporter, "full_name"), kept)

	def test_a_page_that_is_gone_does_not_lose_the_gift(self):
		checkout = self.start_and_get()
		self.stripe.pay(checkout)
		self.page.delete()
		check_checkout(checkout.name)
		(gift,) = self.get_gifts()
		self.assertFalse(gift.donation_page)

	def test_a_deleted_gift_leaves_its_number_to_another(self):
		first, second = self.start_and_get(), self.start_and_get()
		self.stripe.pay(first)
		check_checkout(first.name)
		(gift,) = self.get_gifts()
		frappe.delete_doc(DONATION, gift.name)
		self.stripe.pay(second)
		check_checkout(second.name)
		(new,) = self.get_gifts()
		self.assertEqual(new.name, gift.name)
		self.assertEqual((first.reload().status, first.donation), ("Paid", None))
		self.assertEqual(second.reload().donation, new.name)


class TestJobs(OnlineGivingTestCase):
	def test_the_hourly_job_finds_who_did_not_come_back(self):
		paid, left = self.start_and_get(), self.start_and_get(email="left@example.com")
		self.stripe.pay(paid)
		self.stripe.stored[left.session_id].status = "expired"
		check_open_checkouts()
		self.assertEqual(len(self.get_gifts()), 1)
		self.assertEqual(
			[frappe.db.get_value(CHECKOUT, c.name, "status") for c in (paid, left)], ["Paid", "Expired"]
		)

	def test_one_payment_that_fails_does_not_stop_the_others(self):
		broken, fine = self.start_and_get(), self.start_and_get(email="fine@example.com")
		self.stripe.pay(broken, currency="no currency")
		self.stripe.pay(fine)
		with patch.object(frappe.db, "rollback") as rollback:
			check_open_checkouts()
		rollback.assert_called_once()
		self.log.assert_called_once_with(broken.name)
		self.assertEqual(frappe.db.get_value(CHECKOUT, fine.name, "status"), "Paid")

	def test_an_account_that_does_not_answer_is_asked_once(self):
		checkouts = [self.start_and_get(email=f"giver-{number}@example.com") for number in range(3)]
		self.stripe.error = StripeError("APIConnectionError")
		with patch.object(frappe.db, "rollback"):
			check_open_checkouts()
		self.log.assert_called_once()
		self.assertEqual({frappe.db.get_value(CHECKOUT, c.name, "status") for c in checkouts}, {"Started"})

	def test_a_payment_that_these_keys_do_not_know_is_asked_about_once(self):
		checkout = self.start_and_get()
		self.stripe.stored.clear()
		self.assertEqual(check_checkout(checkout.name), "expired")
		self.assertEqual(frappe.db.get_value(CHECKOUT, checkout.name, "status"), "Expired")

	def test_who_did_not_pay_is_forgotten_after_a_month(self):
		def make_old(days: int, status: str) -> str:
			checkout = self.start_and_get(email=f"{status}-{days}@example.com".lower())
			created = add_to_date(add_days(now_datetime(), -days), minutes=5)
			frappe.db.set_value(CHECKOUT, checkout.name, {"creation": created, "status": status})
			return checkout.name

		# Stripe has not said about a started one that it was not paid.
		kept = [make_old(30, "Expired"), make_old(400, "Paid"), make_old(400, "Started")]
		gone = [make_old(31, "Expired")]
		delete_unpaid_checkouts()
		self.assertEqual([name for name in kept + gone if frappe.db.exists(CHECKOUT, name)], kept)


class TestStripeAccount(IntegrationTestCase):
	"""Which Stripe Settings record gets the gifts. The payments app that brings the doctype is optional."""

	def setUp(self):
		self.addCleanup(frappe.clear_document_cache, SETTINGS, SETTINGS)

	def get_account(self, accounts: list[str], chosen: str = "", publishable_key="pk", secret_key="sk"):
		frappe.db.set_single_value(SETTINGS, "stripe_account", chosen)
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		with (
			patch.object(online_giving, "get_stripe_accounts", return_value=accounts),
			patch.object(online_giving, "_get_secret_key", return_value=secret_key),
			patch.object(online_giving.frappe.db, "get_value", return_value=publishable_key),
		):
			return online_giving.get_stripe_account()

	def test_the_only_account_needs_no_choice(self):
		self.assertEqual(self.get_account(["One"]), "One")
		self.assertIsNone(self.get_account([]))

	def test_several_accounts_need_a_choice(self):
		self.assertIsNone(self.get_account(["One", "Two"]))
		self.assertEqual(self.get_account(["One", "Two"], chosen="Two"), "Two")
		self.assertIsNone(self.get_account(["One"], chosen="Gone"))

	def test_an_account_needs_both_keys(self):
		self.assertIsNone(self.get_account(["One"], secret_key=None))
		self.assertIsNone(self.get_account(["One"], publishable_key=None))

	def test_the_settings_take_only_an_account_that_exists(self):
		settings = frappe.get_doc(SETTINGS)
		settings.stripe_account = "Two"
		with patch.object(online_giving, "get_stripe_accounts", return_value=["One"]):
			self.assertRaisesRegex(frappe.ValidationError, "no Stripe Settings record", settings.save)
