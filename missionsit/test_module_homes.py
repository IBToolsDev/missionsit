# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the module homes' headers: five figures, each with a line under it, and at most three
buttons, so every home reads the same way."""

import importlib
from pathlib import Path

import frappe
from frappe.tests import IntegrationTestCase

STATS = 5
MOST_BUTTONS = 3
GOAL = "Mit Deputation Support Goal"


def get_home_modules() -> list[str]:
	"""The module path of each desk page that builds a module home."""
	app = Path(frappe.get_app_path("missionsit"))
	return sorted(
		".".join(("missionsit", *path.relative_to(app).with_suffix("").parts))
		for path in app.glob("mit_*/page/*/*.py")
		if path.stem == path.parent.name and "mh.home(" in path.read_text()
	)


class TestModuleHomes(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# The Deputation home shows how far the support has come only when there is one goal.
		frappe.db.set_value(GOAL, {"status": ["!=", "Archived"]}, "status", "Archived")
		missionary = frappe.get_doc(
			{"doctype": "Mit Directory Missionaries", "missionary_name": "Home Test Missionary"}
		).insert(ignore_permissions=True)
		frappe.get_doc(
			{
				"doctype": GOAL,
				"goal_name": "Home Test Goal",
				"missionary": missionary.name,
				"monthly_goal": 3000,
			}
		).insert(ignore_permissions=True)

	def test_each_home_has_five_figures_with_a_line_and_at_most_three_buttons(self):
		modules = get_home_modules()
		self.assertGreater(len(modules), 10)
		for module in modules:
			with self.subTest(home=module):
				home = importlib.import_module(module).get_home()
				stats = home.get("stats") or []
				self.assertEqual(len(stats), STATS, [s["label"] for s in stats])
				self.assertLessEqual(len(home.get("actions") or []), MOST_BUTTONS)
				for stat in stats:
					self.assertIn("hint", stat, stat["label"])
