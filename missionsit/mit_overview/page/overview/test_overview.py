# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the figures of the Overview: each opens the list of the records that it counts."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_overview.page.overview import overview
from missionsit.mit_web_app.page.web_app import web_app
from missionsit.mit_web_app.page.web_app.web_app import CAMPAIGN, GIFT_PAGE, PROFILE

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

	def test_the_web_app_figures_are_those_of_the_web_app_home(self):
		self.addCleanup(frappe.db.rollback)
		user, missionary = make_missionary("overview-web")
		other = make_missionary("overview-web-other")[1]
		for person in (missionary, other):
			make({"doctype": PROFILE, "page_title": "Page", "is_published": 1, "missionary": person})
		for is_live in (1, 0):
			about = {"missionary": missionary, "title": f"Gift {is_live}", "campaign_name": f"News {is_live}"}
			make({**about, "doctype": CAMPAIGN, "status": "Active" if is_live else "Draft"})
			make({**about, "doctype": GIFT_PAGE, "is_active": is_live})
		with self.set_user(user):
			figures = {figure["doctype"]: figure for figure in overview.get_dashboard()["web_app"]}
			home = {stat["doctype"]: stat["value"] for stat in web_app.get_home()["stats"]}
			listed = {
				doctype: len(frappe.get_list(doctype, filters=figure["filters"], pluck="name"))
				for doctype, figure in figures.items()
			}
		self.assertEqual({doctype: figure["value"] for doctype, figure in figures.items()}, listed)
		self.assertEqual(listed, {GIFT_PAGE: 1, CAMPAIGN: 1, PROFILE: 1})
		self.assertEqual((home[PROFILE], home[CAMPAIGN]), (1, 1))
