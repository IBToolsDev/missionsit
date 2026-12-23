# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for what follows a pledge: a support goal goes up and down with its missionary's pledges, and the
Overview never adds pledges of different frequencies."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_overview.page.overview import overview
from missionsit.mit_stewardship.test_stewardship_records import make_supporter
from missionsit.patches import drop_pledges_committed_card, reopen_support_goals

PLEDGE = "Mit Stewardship Pledge"
GOAL = "Mit Deputation Support Goal"


class TestPledges(IntegrationTestCase):
	def setUp(self):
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
				"frequency": "Monthly",
				"status": "Giving",
				"start_date": today(),
				**values,
			}
		)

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
		reopen_support_goals.execute()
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
