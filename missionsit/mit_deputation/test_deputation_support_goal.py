# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for support goals: progress counts the pledges in the goal's currency."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.patches import count_goal_pledges_in_one_currency

GOAL = "Mit Deputation Support Goal"


class TestDeputationSupportGoal(IntegrationTestCase):
	def test_a_pledge_in_another_currency_is_left_out(self):
		_, missionary = make_missionary("currency")
		for amount, currency in ((100, "USD"), (50, None), (10000, "JPY")):
			pledge = frappe.get_doc(
				{
					"doctype": "Mit Stewardship Pledge",
					"missionary": missionary,
					"amount": amount,
					"currency": currency,
					"frequency": "Monthly",
				}
			).insert(ignore_mandatory=True)
			# A new pledge starts in the site's currency; an old one may have none.
			pledge.db_set("currency", currency)
		values = {"goal_name": "Test goal", "missionary": missionary, "monthly_goal": 5000, "currency": "USD"}
		goal = make({"doctype": GOAL, **values})
		self.assertEqual((goal.pledged_monthly, goal.pledge_count, goal.status), (150, 2, "Active"))
		goal.run_method("onload")
		self.assertIn("1 amount", goal.get_onload("left_out"))

		# As a site stored it before.
		goal.db_set({"pledged_monthly": 10150, "status": "Reached"})
		count_goal_pledges_in_one_currency.execute()
		goal.reload()
		self.assertEqual((goal.pledged_monthly, goal.status), (150, "Active"))

		# One that somebody marked as reached stays so when no pledge was left out.
		frappe.db.delete("Mit Stewardship Pledge", {"missionary": missionary, "currency": "JPY"})
		goal.db_set("status", "Reached")
		count_goal_pledges_in_one_currency.execute()
		self.assertEqual(frappe.db.get_value(GOAL, goal.name, "status"), "Reached")
