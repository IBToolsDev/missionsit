# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Support Goal: it follows its missionary's pledges both ways, in its own currency."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.patches import reopen_support_goals

GOAL = "Mit Deputation Support Goal"


class TestSupportGoal(IntegrationTestCase):
	def setUp(self):
		_, self.missionary = make_missionary("goal")
		self.addCleanup(frappe.db.rollback)
		self.goal = make(
			{
				"doctype": GOAL,
				"goal_name": "Full support",
				"missionary": self.missionary,
				"monthly_goal": 100,
				"currency": "USD",
			}
		).name

	def pledge(self, amount: float, currency: str = "USD"):
		supporter = {"doctype": "Mit Contacts Supporter", "full_name": "Goal Giver"}
		return make(
			{
				"doctype": "Mit Stewardship Pledge",
				"supporter": make({**supporter, "missionary": self.missionary}).name,
				"missionary": self.missionary,
				"amount": amount,
				"currency": currency,
				"status": "Giving",
				"start_date": today(),
			}
		)

	def values(self) -> tuple:
		return frappe.db.get_value(GOAL, self.goal, ["status", "pledged_monthly"])

	def test_a_goal_opens_again_when_its_pledges_stop(self):
		pledge = self.pledge(100)
		self.assertEqual(self.values(), ("Reached", 100))
		pledge.status = "Lapsed"
		pledge.save()
		self.assertEqual(self.values(), ("Active", 0))
		frappe.db.set_value(GOAL, self.goal, "status", "Archived")
		pledge.status = "Giving"
		pledge.save()
		self.assertEqual(self.values(), ("Archived", 0))

	def test_a_goal_counts_its_own_currency(self):
		self.pledge(5000, "KES")
		self.pledge(40)
		self.assertEqual(self.values(), ("Active", 40))
		goal = frappe.get_doc(GOAL, self.goal)
		goal.run_method("onload")
		self.assertIn("1 amount ", goal.get_onload("left_out"))

	def test_the_patch_corrects_old_goals(self):
		frappe.db.set_value(GOAL, self.goal, {"status": "Reached", "pledged_monthly": 100})
		reopen_support_goals.execute()
		self.assertEqual(self.values(), ("Active", 0))
