# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for gifts by card that repeat: from the first payment, through each later one, to the last."""

from unittest.mock import patch

import frappe
from frappe.utils import add_days, getdate, now_datetime, today

from missionsit.api.giving import stop_gift
from missionsit.api.web import get_portal
from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_stewardship import online_giving
from missionsit.mit_stewardship.doctype.mit_stewardship_fund.mit_stewardship_fund import FUND
from missionsit.mit_stewardship.doctype.mit_stewardship_recurring_donation.mit_stewardship_recurring_donation import (
	advance_due_recurring_donations,
)
from missionsit.mit_stewardship.online_giving import (
	PLEDGE,
	RECURRING,
	StripeError,
	check_checkout,
	check_open_checkouts,
	check_subscription,
	check_subscriptions,
)
from missionsit.mit_stewardship.test_online_giving import EMAIL, SUPPORTER, OnlineGivingTestCase

DOWN = StripeError("APIConnectionError: no answer")


class RecurringGivingTestCase(OnlineGivingTestCase):
	def setUp(self):
		super().setUp()
		self.page.db_set("allow_recurring", 1)
		self.key = self.enterContext(patch.object(online_giving, "_get_secret_key", return_value="sk"))
		# The daily job asks about every gift by card of the site.
		frappe.db.set_value(RECURRING, {"stripe_account": ["is", "set"]}, "stripe_account", None)

	def give(self, frequency: str = "Monthly", **values):
		"""A giver starts a gift that repeats and pays the first time. Returns the Recurring Donation."""
		checkout = self.start_and_get(frequency=frequency, **values)
		self.stripe.pay(checkout)
		self.assertEqual(check_checkout(checkout.name), "paid")
		checkout.reload()
		return frappe.get_doc(RECURRING, checkout.recurring_donation)

	def make_pledge(self, **values):
		"""A promise of the giver, from before they give online."""
		supporter = {"doctype": SUPPORTER, "missionary": self.missionary, "email": EMAIL}
		supporter = make({**supporter, "full_name": "Lydia Purple"}).name
		pledge = {"doctype": PLEDGE, "supporter": supporter, "start_date": "2026-01-01", "amount": 40}
		return make({**pledge, "currency": "USD", "frequency": "Monthly", "status": "Promised", **values})

	def get_subscription(self, gift):
		return self.stripe.stored[gift.gateway_subscription_id]

	def set_status(self, gift, status: str) -> None:
		gift.reload()
		gift.status = status
		gift.save()

	def make_giver(self, email: str) -> str:
		user = {"doctype": "User", "email": email, "first_name": "Giver", "send_welcome_email": 0}
		return make(user).name

	def stop_as(self, user: str, gift) -> dict:
		frappe.set_user(user)
		try:
			return stop_gift(gift.name)
		finally:
			frappe.set_user("Administrator")


class TestStart(RecurringGivingTestCase):
	def test_a_gift_repeats_as_the_giver_chose(self):
		wanted = {"Monthly": ("month", 1), "Quarterly": ("month", 3), "Annual": ("year", 1)}
		for frequency, (interval, count) in wanted.items():
			with self.subTest(frequency):
				self.start(frequency=frequency)
				sent = self.stripe.sent[-1]
				self.assertEqual(sent["mode"], "subscription")
				repeats = sent["line_items"][0]["price_data"]["recurring"]
				self.assertEqual((repeats["interval"], repeats["interval_count"]), (interval, count))

	def test_a_page_for_one_time_gifts_takes_no_other(self):
		self.assert_refused("one-time gifts only", self.make_page("One time"), frequency="Monthly")
		self.assert_refused("one-time gifts only", frequency="Every hour")

	def test_the_first_payment_starts_the_recurring_gift(self):
		gift = self.give(amount="40")
		self.assertEqual((gift.amount, gift.currency, gift.frequency), (40, "USD", "Monthly"))
		self.assertEqual((gift.status, gift.missionary), ("Active", self.missionary))
		self.assertEqual((str(gift.start_date), str(gift.next_payment_date)), ("2026-03-02", "2026-04-01"))
		(donation,) = self.get_gifts()
		self.assertEqual((donation.is_recurring, donation.recurring_donation), (1, gift.name))
		self.assertEqual((donation.amount, donation.supporter), (40, gift.supporter))

	def test_the_gift_pays_the_only_pledge_of_its_giver(self):
		pledge = self.make_pledge()
		self.assertEqual(self.give(amount="40").pledge, pledge.name)
		pledge.reload()
		self.assertEqual((pledge.received, pledge.status), (40, "Giving"))
		# A second gift is on top of the pledge.
		self.assertFalse(self.give(amount="5").pledge)

	def test_a_gift_pays_only_a_pledge_in_its_own_currency(self):
		self.make_pledge(amount=10)
		euros = self.make_page("Gifts in euros", currency="EUR", allow_recurring=1)
		self.assertFalse(self.give(page=euros, amount="100").pledge)

	def test_a_first_payment_that_fails_starts_nothing(self):
		checkout = self.start_and_get(frequency="Monthly")
		ended = frappe._dict(id="sub_failed", status="incomplete_expired")
		self.stripe.pay(checkout, payment_status="unpaid", subscription=ended)
		self.assertEqual(check_checkout(checkout.name), "expired")
		self.assertFalse(frappe.db.exists(RECURRING, {"missionary": self.missionary}))


class TestRenewal(RecurringGivingTestCase):
	def test_each_payment_becomes_one_gift(self):
		campaign = self.make_campaign(self.missionary)
		gift = self.give(campaign=campaign.name)
		subscription = self.get_subscription(gift)
		self.stripe.charge(subscription, 1, 2500)
		self.stripe.charge(subscription, 2, 3000, "eur")
		# The job runs twice, and once more in between.
		self.stripe.while_asked = lambda: check_subscription(gift.name)
		check_subscriptions()
		check_subscriptions()

		gifts = self.get_gifts(recurring_donation=gift.name)
		self.assertEqual([(g.amount, g.currency) for g in gifts], [(25, "USD"), (25, "USD"), (30, "EUR")])
		self.assertEqual([str(g.donation_date) for g in gifts], ["2026-03-02", "2026-04-01", "2026-05-01"])
		self.assertEqual({g.campaign for g in gifts}, {campaign.name})
		self.assertEqual({g.donation_page for g in gifts}, {self.page.name})
		self.assertEqual(str(frappe.db.get_value(RECURRING, gift.name, "next_payment_date")), "2026-05-31")

	def test_a_campaign_that_is_over_gets_no_more_gifts(self):
		campaign = self.make_campaign(self.missionary)
		gift = self.give(campaign=campaign.name)
		campaign.db_set("status", "Completed")
		self.stripe.charge(self.get_subscription(gift), 1, 2500)
		check_subscription(gift.name)
		self.assertEqual([g.campaign for g in self.get_gifts()], [campaign.name, None])

	def test_a_campaign_gets_no_gifts_after_its_last_day(self):
		campaign = self.make_campaign(self.missionary, end_date=today())
		gift = self.give(campaign=campaign.name)
		campaign.db_set({"start_date": "2026-01-01", "end_date": "2026-04-01"})
		self.assertFalse(self.start_and_get(campaign=campaign.name).campaign)
		for month in (1, 2):
			self.stripe.charge(self.get_subscription(gift), month, 2500)
		# The job runs later than the last day, on which the second payment came.
		check_subscription(gift.name)
		self.assertEqual([g.campaign for g in self.get_gifts()], [campaign.name, campaign.name, None])

	def test_a_fund_that_went_to_another_missionary_does_not_lose_the_payments(self):
		fund = make({"doctype": FUND, "fund_name": "Shared until today"})
		default = make({"doctype": FUND, "fund_name": "Own", "missionary": self.missionary, "is_default": 1})
		self.page.db_set("fund", fund.name)
		gift = self.give()
		once = self.start_and_get()
		_user, other = make_missionary("fund-owner")
		fund.missionary = other
		fund.save()
		self.assertIn("in 1 recurring gifts and 1 gift pages", str(frappe.get_message_log()[-1]))

		self.stripe.charge(self.get_subscription(gift), 1, 2500)
		self.stripe.pay(once)
		check_subscriptions()
		check_open_checkouts()
		self.log.assert_not_called()
		self.assertEqual([g.fund for g in self.get_gifts()], [fund.name, default.name, default.name])

	def test_a_refunded_gift_that_was_deleted_stays_deleted(self):
		gift = self.give()
		self.stripe.charge(self.get_subscription(gift), 1, 2500)
		check_subscription(gift.name)
		renewal = self.get_gifts()[-1]
		frappe.delete_doc("Mit Stewardship Donation", renewal.name)
		check_subscription(gift.name)
		self.assertEqual(len(self.get_gifts()), 1)

	def test_a_failing_card_leaves_the_gift_overdue(self):
		gift = self.give()
		subscription = self.get_subscription(gift)
		subscription.update({"status": "past_due", "current_period_end": subscription.current_period_end * 2})
		check_subscription(gift.name)
		gift.reload()
		self.assertEqual((gift.status, str(gift.next_payment_date)), ("Active", "2026-04-01"))

	def test_a_gift_that_ended_at_stripe_ends_here(self):
		gift = self.give()
		subscription = self.get_subscription(gift)
		self.stripe.charge(subscription, 1, 2500)
		subscription.status = "canceled"
		check_subscriptions()
		self.assertEqual(frappe.db.get_value(RECURRING, gift.name, "status"), "Cancelled")
		self.assertEqual(len(self.get_gifts()), 2)

	def test_a_payment_from_just_before_the_end_is_not_lost(self):
		gift = self.give()
		self.stripe.charge(self.get_subscription(gift), 1, 2500)
		self.set_status(gift, "Cancelled")
		check_subscriptions()
		self.assertEqual(len(self.get_gifts()), 2)
		self.assertEqual(frappe.db.get_value(RECURRING, gift.name, "status"), "Cancelled")

		long_ago = add_days(now_datetime(), -20)
		frappe.db.set_value(RECURRING, gift.name, "modified", long_ago, update_modified=False)
		self.stripe.error = DOWN
		check_subscriptions()
		self.log.assert_not_called()

	def test_only_a_gift_without_a_card_moves_on_by_itself(self):
		by_card = self.give()
		by_hand = {"doctype": RECURRING, "supporter": by_card.supporter, "missionary": self.missionary}
		by_hand = make({**by_hand, "amount": 10, "start_date": add_days(today(), -1)})
		advance_due_recurring_donations()
		self.assertEqual(str(frappe.db.get_value(RECURRING, by_card.name, "next_payment_date")), "2026-04-01")
		self.assertGreater(frappe.db.get_value(RECURRING, by_hand.name, "next_payment_date"), getdate())


class TestChange(RecurringGivingTestCase):
	def test_stripe_follows_the_status(self):
		gift = self.give()
		subscription = self.get_subscription(gift)
		self.set_status(gift, "Paused")
		self.assertEqual(subscription.pause_collection, {"behavior": "void"})
		self.set_status(gift, "Active")
		self.assertEqual(subscription.pause_collection, "")
		self.assertEqual(subscription.status, "active")
		self.set_status(gift, "Cancelled")
		self.assertEqual(subscription.status, "canceled")
		with self.assertRaisesRegex(frappe.ValidationError, "has ended at Stripe"):
			self.set_status(gift, "Active")

	def test_a_completed_gift_is_not_charged_again(self):
		gift = self.give()
		self.set_status(gift, "Completed")
		self.assertEqual(self.get_subscription(gift).status, "canceled")
		check_subscriptions()
		self.assertEqual(frappe.db.get_value(RECURRING, gift.name, "status"), "Completed")

	def test_a_gift_does_not_look_stopped_when_stripe_does_not_answer(self):
		gift = self.give()
		self.stripe.error = DOWN
		for status in ("Cancelled", "Paused", "Completed"):
			with self.subTest(status), self.assertRaisesRegex(frappe.ValidationError, "stays as it was"):
				self.set_status(gift, status)
		self.assertEqual(frappe.db.get_value(RECURRING, gift.name, "status"), "Active")

	def test_other_changes_do_not_ask_stripe(self):
		gift = self.give()
		self.stripe.error = DOWN
		gift.notes = "Lydia moved to Philippi."
		gift.save()

	def test_a_gift_that_stripe_does_not_know_can_still_be_closed(self):
		gift = self.give()
		del self.stripe.stored[gift.gateway_subscription_id]
		with self.assertRaisesRegex(frappe.ValidationError, "stays as it was"):
			self.set_status(gift, "Paused")
		self.set_status(gift, "Cancelled")
		self.assertIn("stop it in Stripe", str(frappe.get_message_log()[-1]))
		self.assertEqual(frappe.db.get_value(RECURRING, gift.name, "status"), "Cancelled")

	def test_a_gift_whose_stripe_account_is_gone_can_still_be_closed(self):
		gift = self.give()
		self.key.return_value = None
		self.stripe.error = StripeError("AuthenticationError: No API key provided")
		with self.assertRaisesRegex(frappe.ValidationError, "stays as it was"):
			self.set_status(gift, "Paused")
		self.set_status(gift, "Cancelled")
		self.assertIn("stop it in Stripe", str(frappe.get_message_log()[-1]))

	def test_what_stripe_says_is_not_changed_by_hand(self):
		gift = self.give(amount="40")
		stored = gift.as_dict()
		changes = {"amount": 4000, "currency": "EUR", "frequency": "Annual", "stripe_account": "Other"}
		gift.update(
			{**changes, "gateway_subscription_id": "sub_other", "last_payment_on": "2020-01-01 00:00:00"}
		)
		gift.save()
		gift.reload()
		for field in (*changes, "gateway_subscription_id", "last_payment_on"):
			self.assertEqual(gift.get(field), stored[field], field)

		new = {"doctype": RECURRING, "supporter": gift.supporter, "missionary": self.missionary, "amount": 1}
		new = make({**new, "stripe_account": "Test account", "gateway_subscription_id": "sub_other"})
		self.assertFalse(new.stripe_account)

	def test_a_gift_is_stopped_before_it_is_deleted(self):
		gift = self.give()
		with self.assertRaisesRegex(frappe.ValidationError, "Set this gift to Cancelled first"):
			gift.delete()


class TestPledge(RecurringGivingTestCase):
	"""The pledge that a gift by card pays. It is the pledge that counts as monthly support."""

	def setUp(self):
		super().setUp()
		self.pledge = self.make_pledge()
		self.gift = self.give(amount="40")

	def check_pledge(self, status: str) -> None:
		self.assertEqual(self.pledge.reload().status, status)

	def test_a_pledge_pauses_and_goes_on_with_its_gift(self):
		self.set_status(self.gift, "Paused")
		self.check_pledge("Paused")
		self.set_status(self.gift, "Active")
		self.check_pledge("Giving")
		self.set_status(self.gift, "Completed")
		self.check_pledge("Ended")

	def test_a_gift_that_its_giver_stops_is_no_monthly_support_any_more(self):
		goal = {"doctype": "Mit Deputation Support Goal", "goal_name": "Support", "monthly_goal": 100}
		goal = make({**goal, "missionary": self.missionary, "currency": "USD"})
		self.assertEqual(goal.pledged_monthly, 40)
		giver = self.make_giver(EMAIL)
		self.stop_as(giver, self.gift)
		self.check_pledge("Lapsed")
		self.assertEqual(goal.reload().pledged_monthly, 0)
		frappe.set_user(giver)
		portal = get_portal()
		self.assertEqual((portal["recurring"], portal["pledges"]), ([], []))

	def test_a_gift_that_ended_at_stripe_ends_its_pledge(self):
		self.get_subscription(self.gift).status = "canceled"
		check_subscriptions()
		self.check_pledge("Lapsed")

	def test_a_pledge_that_another_gift_pays_goes_on(self):
		by_hand = {"doctype": RECURRING, "supporter": self.gift.supporter, "missionary": self.missionary}
		make({**by_hand, "amount": 40, "start_date": today(), "pledge": self.pledge.name})
		self.set_status(self.gift, "Cancelled")
		self.check_pledge("Giving")

	def test_a_pledge_that_was_ended_by_hand_stays_so(self):
		self.pledge.db_set("status", "Ended")
		self.set_status(self.gift, "Cancelled")
		self.check_pledge("Ended")

	def test_the_member_portal_shows_a_gift_and_its_pledge_once(self):
		frappe.set_user(self.make_giver(EMAIL))
		for status in ("Active", "Paused"):
			self.gift.db_set("status", status)
			portal = get_portal()
			self.assertEqual([gift.name for gift in portal["recurring"]], [self.gift.name])
			self.assertEqual(portal["pledges"], [])


class TestPortal(RecurringGivingTestCase):
	"""What a signed-in giver can do. Their records are the ones with their email."""

	def test_a_giver_stops_their_own_gift(self):
		gift = self.give()
		giver = self.make_giver(EMAIL)
		frappe.set_user(giver)
		(shown,) = get_portal()["recurring"]
		self.assertEqual((shown.name, shown.can_stop), (gift.name, True))
		self.assertNotIn("stripe_account", shown)

		self.stop_as(giver, gift)
		self.assertEqual(self.get_subscription(gift).status, "canceled")
		self.assertEqual(frappe.db.get_value(RECURRING, gift.name, "status"), "Cancelled")
		self.assertRaises(frappe.PermissionError, self.stop_as, giver, gift)

	def test_nobody_stops_the_gift_of_another(self):
		gift = self.give()
		for user in (self.make_giver("stranger-online@example.com"), "Guest"):
			with self.subTest(user):
				self.assertRaises(frappe.PermissionError, self.stop_as, user, gift)
		self.assertEqual(self.get_subscription(gift).status, "active")
		self.assertEqual(frappe.db.get_value(RECURRING, gift.name, "status"), "Active")

	def test_a_giver_does_not_read_that_a_gift_has_stopped_when_it_has_not(self):
		gift = self.give()
		giver = self.make_giver(EMAIL)
		self.stripe.error = DOWN
		with self.assertRaisesRegex(frappe.ValidationError, "could not be stopped"):
			self.stop_as(giver, gift)
		self.stripe.error = None
		del self.stripe.stored[gift.gateway_subscription_id]
		with self.assertRaisesRegex(frappe.ValidationError, "could not be stopped"):
			self.stop_as(giver, gift)
		self.assertEqual(frappe.db.get_value(RECURRING, gift.name, "status"), "Active")

	def test_a_gift_without_a_card_has_no_stop_button(self):
		gift = self.give()
		gift.db_set("stripe_account", None)
		giver = self.make_giver(EMAIL)
		frappe.set_user(giver)
		(shown,) = get_portal()["recurring"]
		self.assertFalse(shown.can_stop)
		self.assertRaises(frappe.PermissionError, self.stop_as, giver, gift)
