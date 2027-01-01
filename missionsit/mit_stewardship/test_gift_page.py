# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the public gift page: it says how to give, in the words of Stewardship Settings when there are
any, and has no form for a card."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import set_request
from frappe.website.serve import get_response

from missionsit.mit_configs.page.configs.configs import _checklist
from missionsit.mit_deputation.test_deputation_log import make, make_missionary

PAGE = "Mit Stewardship Donation Page"
SETTINGS = "Mit Configs Stewardship Settings"


class TestGiftPage(IntegrationTestCase):
	def setUp(self):
		self.addCleanup(frappe.clear_document_cache, SETTINGS, SETTINGS)
		self.addCleanup(frappe.db.rollback)
		self.addCleanup(frappe.set_user, "Administrator")
		frappe.set_user("Administrator")
		_, missionary = make_missionary("gift-page")
		self.page = make(
			{"doctype": PAGE, "title": "Gift Page Test", "missionary": missionary, "is_active": 1}
		)

	def write_ways(self, text: str) -> None:
		settings = frappe.get_doc(SETTINGS)
		settings.update({"ways_to_give": text, "take_gifts_online": 0})
		settings.save()

	def open(self) -> tuple[int, str]:
		"""The page as a visitor reads it."""
		frappe.set_user("Guest")
		set_request(method="GET", path=f"/donate/{self.page.slug}")
		self.addCleanup(setattr, frappe.local, "request", None)
		response = get_response()
		frappe.set_user("Administrator")
		return response.status_code, response.get_data(as_text=True)

	def is_step_done(self) -> bool:
		return next(step["done"] for step in _checklist() if step["label"] == "Say how people can give")

	def test_the_page_shows_the_ways_to_give(self):
		self.write_ways("<p>Mail a check to <b>Box 12</b>.</p>")
		status, html = self.open()
		self.assertEqual(status, 200)
		self.assertIn("Mail a check to <b>Box 12</b>.", html)
		self.assertIn("Please say that your gift is for Gift Page Test.", html)
		self.assertNotIn("Online giving is not open yet", html)
		self.assertNotIn("start_checkout", html)
		self.assertNotIn("Give securely", html)
		self.assertTrue(self.is_step_done())

	def test_without_ways_the_page_sends_the_visitor_to_the_mission(self):
		for text in ("", "<div class='ql-editor'><p><br></p></div>"):
			with self.subTest(text=text):
				self.write_ways(text)
				status, html = self.open()
				self.assertEqual(status, 200)
				self.assertIn("Online giving is not open yet", html)
				self.assertFalse(self.is_step_done())

	def test_a_page_that_is_off_does_not_open(self):
		self.page.db_set("is_active", 0)
		self.assertEqual(self.open()[0], 404)
