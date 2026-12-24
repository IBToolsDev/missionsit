# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for what follows a pledge: it keeps what its gifts add up to, a recurring gift that pays it counts
once, every page and support goal counts the same support, and the Overview never adds pledges of different
frequencies."""

import frappe
from frappe.desk.search import search_link
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, add_months, getdate, today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_missionary.page.missionary import missionary as missionary_home
from missionsit.mit_overview.page.overview import overview
from missionsit.mit_stewardship.doctype.mit_stewardship_recurring_donation.mit_stewardship_recurring_donation import (
	advance_due_recurring_donations,
)
from missionsit.mit_stewardship.page.stewardship import stewardship
from missionsit.mit_stewardship.test_stewardship_records import make_supporter
from missionsit.patches import (
	add_up_gifts_to_pledges,
	count_goal_pledges_in_one_currency,
	drop_pledges_committed_card,
)
from missionsit.test_module_homes import use_currency

PLEDGE = "Mit Stewardship Pledge"
GOAL = "Mit Deputation Support Goal"
DONATION = "Mit Stewardship Donation"
RECURRING = "Mit Stewardship Recurring Donation"


class TestPledges(IntegrationTestCase):
	def setUp(self):
		use_currency(self, "USD")
		self.user, self.missionary = make_missionary("pledges")
		self.supporter = make_supporter(self.missionary, "Pledge Giver")

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def pledge(self, amount: float, **values):
		return make(
			{
				"doctype": PLEDGE,
				"missionary": self.missionary,
				"supporter": self.supporter,
				"amount": amount,
				"currency": "USD",
				"frequency": "Monthly",
				"status": "Giving",
				"start_date": today(),
				**values,
			}
		)

	def gift(self, amount: float, pledge=None, **values):
		return make(
			{
				"doctype": DONATION,
				"missionary": self.missionary,
				"supporter": self.supporter,
				"pledge": pledge and pledge.name,
				"amount": amount,
				"currency": "USD",
				"donation_date": today(),
				**values,
			}
		)

	def recurring(self, amount: float, pledge=None, **values):
		return make(
			{
				"doctype": RECURRING,
				"missionary": self.missionary,
				"supporter": self.supporter,
				"pledge": pledge and pledge.name,
				"amount": amount,
				"currency": "USD",
				"frequency": "Monthly",
				"start_date": today(),
				**values,
			}
		)

	def check_received(self, pledge, received: float, last=None) -> None:
		pledge.reload()
		self.assertEqual((pledge.received, pledge.last_gift_on), (received, last and getdate(last)))

	def goal(self, amount: float, **values):
		return make(
			{
				"doctype": GOAL,
				"goal_name": "Support",
				"missionary": self.missionary,
				"monthly_goal": amount,
				**values,
			}
		)

	def test_a_support_goal_goes_down_again_when_pledges_end(self):
		pledge = self.pledge(125)
		goal, archived = self.goal(100), self.goal(100, status="Archived")
		self.assertEqual((goal.status, goal.percent_reached), ("Reached", 100))
		pledge.status = "Lapsed"
		pledge.save()
		self.assertEqual((goal.reload().status, goal.pledged_monthly, goal.percent_reached), ("Active", 0, 0))
		pledge.status = "Giving"
		pledge.save()
		self.assertEqual(goal.reload().status, "Reached")
		pledge.delete()
		self.assertEqual((goal.reload().status, archived.reload().status), ("Active", "Archived"))

	def test_goals_that_stayed_reached_are_worked_out_again(self):
		goal = self.goal(100)
		goal.db_set({"status": "Reached", "pledged_monthly": 125, "percent_reached": 100})
		count_goal_pledges_in_one_currency.execute()
		self.assertEqual((goal.reload().status, goal.pledged_monthly, goal.percent_reached), ("Active", 0, 0))

	def test_no_card_adds_pledges_of_different_frequencies(self):
		self.pledge(100)
		self.pledge(1200, frequency="Annual")
		frappe.set_user(self.user)
		pledges = [c["name"] for c in overview.get_dashboard()["cards"] if c["document_type"] == PLEDGE]
		self.assertFalse(pledges)
		self.assertEqual(overview.get_trend("pledges", "monthly")["values"], [200])

	def test_the_card_leaves_the_pages_that_show_it(self):
		card = "Pledges Committed"
		if not frappe.db.exists("Number Card", card):
			make(
				{
					"doctype": "Number Card",
					"name": card,
					"label": card,
					"type": "Document Type",
					"document_type": PLEDGE,
					"function": "Count",
				}
			)
		dashboard = make(
			{
				"doctype": "Dashboard",
				"dashboard_name": "Pledge Test",
				"charts": [{"chart": "Pledges by Status"}],
				"cards": [{"card": card}],
			}
		).name
		drop_pledges_committed_card.execute()
		self.assertFalse(frappe.db.exists("Number Card", card))
		self.assertFalse(frappe.get_doc("Dashboard", dashboard).cards)

	def test_a_pledge_keeps_what_its_gifts_add_up_to(self):
		pledge, other = self.pledge(100), self.pledge(50)
		opened_earlier = frappe.get_doc(PLEDGE, pledge.name)
		earlier = add_days(today(), -40)
		first, second = self.gift(100, pledge, donation_date=earlier), self.gift(30, pledge)
		self.check_received(pledge, 130, today())
		opened_earlier.save()
		self.check_received(pledge, 130, today())
		second.pledge = other.name
		second.save()
		self.check_received(pledge, 100, earlier)
		self.check_received(other, 30, today())
		first.delete()
		self.check_received(pledge, 0)

	def test_a_gift_in_another_currency_does_not_count_and_the_form_says_so(self):
		pledge = self.pledge(100, status="Promised")
		self.gift(5000, pledge, currency="KES")
		self.check_received(pledge, 0)
		self.assertEqual(pledge.status, "Promised")
		pledge.run_method("onload")
		self.assertIn("1 amount in another currency", pledge.get_onload("left_out"))

	def test_the_first_gift_moves_a_promised_pledge_to_giving(self):
		pledge, paused = self.pledge(100, status="Promised"), self.pledge(100, status="Paused")
		self.gift(100, pledge)
		self.gift(100, paused)
		self.assertEqual((pledge.reload().status, paused.reload().status), ("Giving", "Paused"))

	def test_a_recurring_gift_that_pays_a_giving_pledge_counts_once(self):
		frappe.db.set_value(
			"Mit Directory Missionaries", self.missionary, {"full_support_target": 1000, "currency": "USD"}
		)
		pledge = self.pledge(100)
		self.recurring(100, pledge)
		self.recurring(25)
		frappe.set_user(self.user)

		def committed() -> set:
			"""What the Overview and the Stewardship and Missionary homes say. They all say the same."""
			homes = stewardship.get_home(), missionary_home.get_home()
			figures = [
				s["value"] for home in homes for s in home["stats"] if s["label"] == "Committed a month"
			]
			support = next(s for s in homes[1]["sections"] if s["key"] == "support")["rows"][0]["value"]
			return {overview.get_support()["committed"], support, *figures}

		self.assertEqual(committed(), {125})
		# Neither a paused pledge nor a one-time one is part of the month, so the recurring gift is.
		pledge.db_set("status", "Paused")
		self.assertEqual(committed(), {125})
		pledge.db_set({"status": "Giving", "frequency": "One-time"})
		self.assertEqual(committed(), {125})

	def test_a_recurring_gift_in_another_currency_than_its_pledge_counts_too(self):
		goal = self.goal(100, currency="USD")
		self.recurring(60, self.pledge(10), currency="EUR", frequency="Quarterly")
		frappe.set_user(self.user)
		committed = next(s for s in stewardship.get_home()["stats"] if s["label"] == "Committed a month")
		self.assertIn("20.00", committed["value"])
		self.assertIn("10.00", committed["value"])
		frappe.set_user("Administrator")
		goal.run_method("onload")
		self.assertIn("1 amount in another currency", goal.get_onload("left_out"))

	def test_a_promise_that_a_recurring_gift_pays_is_not_promised_again(self):
		frappe.db.set_value("Mit Directory Missionaries", self.missionary, "full_support_target", 1000)
		self.pledge(40, status="Promised")
		self.recurring(100, self.pledge(100, status="Promised"))
		frappe.set_user(self.user)
		support = overview.get_support()
		self.assertEqual((support["committed"], support["promised"]), (100, 40))

	def test_a_support_goal_counts_recurring_gifts_that_pay_no_pledge(self):
		goal = self.goal(200)
		pledge = self.pledge(100, status="Promised")
		self.recurring(100, pledge)
		gift = self.recurring(300, frequency="Quarterly")
		self.assertEqual((goal.reload().pledged_monthly, goal.pledge_count, goal.status), (200, 1, "Reached"))
		gift.status = "Cancelled"
		gift.save()
		self.assertEqual((goal.reload().pledged_monthly, goal.status), (100, "Active"))
		self.recurring(50).delete()
		self.assertEqual(goal.reload().pledged_monthly, 100)

	def test_an_older_gift_of_nothing_does_not_stop_the_daily_job(self):
		yesterday = add_days(today(), -1)
		gifts = [self.recurring(10, start_date=yesterday) for _number in range(3)]
		gifts[1].db_set("amount", 0)
		advance_due_recurring_donations()
		self.assertEqual(
			{gift.reload().next_payment_date for gift in gifts}, {getdate(add_months(yesterday, 1))}
		)

	def test_a_gift_of_a_recurring_gift_counts_for_its_pledge(self):
		pledge = self.pledge(100)
		gift = self.gift(100, recurring_donation=self.recurring(100, pledge).name)
		self.assertEqual(gift.pledge, pledge.name)
		self.check_received(pledge, 100, today())

	def test_a_list_to_choose_from_tells_two_pledges_apart(self):
		self.pledge(50)
		self.pledge(600, frequency="Annual")

		found = search_link(PLEDGE, "", filters={"supporter": self.supporter})
		self.assertEqual(
			{tuple(part.strip() for part in row["description"].split(",")[-3:]) for row in found},
			{("50.0", "Monthly", "Giving"), ("600.0", "Annual", "Giving")},
		)

	def test_the_home_shows_what_came_in_of_what_was_pledged(self):
		monthly, yearly = self.pledge(100), self.pledge(1200, frequency="Annual")
		one_time, promised = self.pledge(500, frequency="One-time"), self.pledge(70, status="Promised")
		earlier = add_days(today(), -800)
		for pledge, amount in ((monthly, 40), (yearly, 300), (one_time, 200)):
			self.gift(amount, pledge)
			self.gift(50, pledge, donation_date=earlier)
		self.gift(10)
		self.assertEqual(promised.reload().received, 0)
		frappe.set_user(self.user)
		block = next(s for s in stewardship.get_home()["sections"] if s["key"] == "pledged")
		self.assertEqual(
			{row["name"]: (row["value"], row["target"]) for row in block["rows"]},
			{"Monthly": (40, 100), "Annual": (300, 1200), "One-time": (250, 500)},
		)
		self.assertEqual(block["currency"], "USD")

	def test_pledges_from_before_get_what_they_received(self):
		pledge, empty = self.pledge(100, status="Promised"), self.pledge(100)
		self.gift(100, pledge)
		pledge.db_set({"received": 0, "last_gift_on": None, "status": "Promised"})
		modified = frappe.db.get_value(PLEDGE, pledge.name, "modified")
		add_up_gifts_to_pledges.execute()
		self.check_received(pledge, 100, today())
		self.check_received(empty, 0)
		self.assertEqual((pledge.status, pledge.modified), ("Promised", modified))
