# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the public gift page: it offers its form only while online giving is switched on and set up."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import set_request
from frappe.website.serve import get_response

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_stewardship.doctype.payments import stripe

SETTINGS = "Mit Configs Web App Settings"
FORM = 'id="missionsit-donate-form"'


class TestGiftPage(IntegrationTestCase):
	def setUp(self):
		missionary = make_missionary("gift-page")[1]
		page = {
			"doctype": "Mit Stewardship Donation Page",
			"title": "Gift page test",
			"missionary": missionary,
		}
		self.page = make(page)

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()
		frappe.clear_document_cache(SETTINGS, SETTINGS)

	def open_page(self, giving: int, account: str | None) -> str:
		frappe.db.set_single_value(SETTINGS, "enable_donations", giving)
		self.enterContext(patch.object(stripe, "_default_stripe_account", return_value=account))
		frappe.set_user("Guest")
		set_request(method="GET", path=f"/donate/{self.page.slug}")
		response = get_response()
		self.assertEqual(response.status_code, 200)
		return response.get_data(as_text=True)

	def assert_closed(self, giving: int, account: str | None, reason: str) -> None:
		html = self.open_page(giving, account)
		self.assertIn("Gift page test", html)
		self.assertIn(reason, html)
		self.assertNotIn(FORM, html)
		with self.assertRaisesRegex(frappe.ValidationError, reason):
			stripe.start_checkout(self.page.name, "gift-page@example.com", 25)

	def test_a_page_takes_no_gifts_while_giving_is_switched_off(self):
		self.assert_closed(0, "Stripe - USD", "Online giving is paused for now")

	def test_a_page_takes_no_gifts_without_a_gateway(self):
		self.assert_closed(1, None, "Online giving is not set up yet")

	def test_a_page_offers_its_form_when_giving_works(self):
		self.assertIn(FORM, self.open_page(1, "Stripe - USD"))
