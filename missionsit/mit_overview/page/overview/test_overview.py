# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the figures of the Overview: each opens the list of the records that it counts."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.mit_overview.page.overview import overview

TASK = "Mit Correspondence Ministry Task"


class TestOverviewCards(IntegrationTestCase):
	def test_a_figure_opens_the_list_that_it_counts(self):
		self.addCleanup(frappe.db.rollback)
		missionary = frappe.get_doc(
			{"doctype": "Mit Directory Missionaries", "missionary_name": "Card Test Missionary"}
		).insert()
		for status in ("Open", "Completed"):
			task = {"doctype": TASK, "title": f"Card test {status}", "task_type": "Call", "status": status}
			frappe.get_doc(dict(task, missionary=missionary.name)).insert()
		for card in overview.get_dashboard()["cards"]:
			if card["function"] != "Count":
				continue
			with self.subTest(card=card["name"]):
				listed = frappe.get_list(
					card["document_type"], filters=card["filters"], pluck="name", limit_page_length=0
				)
				self.assertEqual(card["value"], len(listed))
		tasks = next(card for card in overview.get_dashboard()["cards"] if card["name"] == "Open Tasks")
		self.assertEqual(tasks["filters"], {"status": "Open"})
