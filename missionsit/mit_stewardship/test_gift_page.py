# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the public gift page: its form, what it says while giving is closed, and the thank-you."""

from unittest.mock import patch
from urllib.parse import urlencode

import frappe
from frappe.utils import set_request
from frappe.website.serve import get_response

from missionsit.api.web import get_site
from missionsit.mit_deputation.test_deputation_log import make_missionary
from missionsit.mit_stewardship.online_giving import StripeError
from missionsit.mit_stewardship.test_online_giving import DONATION, SETTINGS, OnlineGivingTestCase
from missionsit.www.donate import get_checkout

FORM = 'id="missionsit-donate-form"'


class TestGiftPage(OnlineGivingTestCase):
	def open_page(self, page=None, status: int = 200, user: str = "Guest", **query) -> str:
		frappe.set_user(user)
		set_request(method="GET", path=f"/donate/{(page or self.page).slug}", query_string=urlencode(query))
		frappe.local.form_dict = frappe._dict(query)
		response = get_response()
		frappe.local.request = None
		frappe.set_user("Administrator")
		self.assertEqual(response.status_code, status)
		return response.get_data(as_text=True)

	def assert_closed(self, reason: str) -> None:
		"""Neither the gift page nor the web app offers a gift, and both say why."""
		site = get_site()
		self.assertFalse(site["enable_donations"])
		self.assertIn(reason, site["giving_closed"])
		html = self.open_page()
		self.assertIn(self.page.title, html)
		self.assertIn(reason, html)
		self.assertNotIn(FORM, html)

	def test_a_page_takes_no_gifts_while_giving_is_switched_off(self):
		frappe.db.set_single_value(SETTINGS, "enable_donations", 0)
		frappe.clear_document_cache(SETTINGS, SETTINGS)
		self.assert_closed("Online giving is paused for now")

	def test_a_page_takes_no_gifts_without_a_stripe_account(self):
		self.account.return_value = None
		self.assert_closed("Online giving is not set up yet")

	def test_a_page_offers_its_form_when_giving_works(self):
		self.assertTrue(get_site()["enable_donations"])
		html = self.open_page()
		self.assertIn(FORM, html)
		self.assertIn("Amount (USD)", html)
		self.assertIn('step="0.01"', html)
		self.assertIn('step="1"', self.open_page(self.make_page("Yen", currency="JPY")))

	def test_a_page_that_is_closed_is_not_shown(self):
		self.page.db_set("is_active", 0)
		self.open_page(status=404)

	def test_a_page_names_the_campaign_of_its_missionary(self):
		campaign = self.make_campaign(self.missionary)
		other = self.make_campaign(make_missionary("gift-page-other")[1])
		self.assertIn(campaign.campaign_name, self.open_page(campaign=campaign.name))
		self.assertNotIn(campaign.campaign_name, self.open_page(campaign=other.name))

	def test_who_comes_back_unpaid_can_try_again(self):
		checkout = self.start_and_get()
		for query in ({"back": 1}, {"session_id": checkout.session_id}):
			with self.subTest(query):
				html = self.open_page(**query)
				self.assertIn("nothing was charged", html)
				self.assertIn(FORM, html)

	def test_a_giver_is_thanked_in_the_words_of_the_page(self):
		message = "<p>God <b>bless</b> you</p><script>alert(1)</script>"
		page = self.make_page("Thanks", thank_you_message=message)
		checkout = self.start_and_get(page)
		self.stripe.pay(checkout)
		# Who paid is thanked, also when the page was closed in the meantime.
		page.db_set("is_active", 0)
		html = self.open_page(page, session_id=checkout.session_id)
		self.assertIn("<p>God <b>bless</b> you</p>", html)
		self.assertNotIn("alert(1)", html)
		self.assertIn("$ 25.00", html)
		self.assertNotIn(FORM, html)
		self.assertEqual(len(self.get_gifts()), 1)
		self.commit.assert_called()

		# Another page does not know this payment.
		self.assertIn(FORM, self.open_page(session_id=checkout.session_id))

	def test_only_the_whole_id_finds_a_payment(self):
		self.stripe.pay(self.start_and_get())
		for wrong in (["is", "set"], ["like", "cs_%"], ""):
			frappe.local.form_dict = frappe._dict(session_id=wrong)
			with self.subTest(wrong):
				self.assertIsNone(get_checkout(self.page))

	def test_a_page_offers_a_gift_that_repeats_only_when_it_may(self):
		self.assertNotIn("Every month", self.open_page())
		page = self.make_page("Repeats", allow_recurring=1)
		self.assertIn("Every month", self.open_page(page))
		checkout = self.start_and_get(page, frequency="Monthly")
		self.stripe.pay(checkout)
		self.assertIn("This gift repeats by itself", self.open_page(page, session_id=checkout.session_id))

	def test_names_show_as_they_were_typed(self):
		title = 'Smith & Sons "Roof" <i>'
		self.page.db_set("title", title)
		frappe.db.set_value("User", self.user, "full_name", 'Log "Lydia" <b>')
		html = self.open_page(user=self.user)
		self.assertIn("Smith &amp; Sons &#34;Roof&#34; &lt;i&gt;</h1>", html)
		self.assertNotIn(title, html)
		self.assertIn('value="Log &#34;Lydia&#34; &lt;b&gt;"', html)

	def test_a_giver_who_paid_does_not_read_that_they_did_not(self):
		checkout = self.start_and_get()
		self.stripe.pay(checkout)
		self.stripe.error = StripeError("APIConnectionError")
		with patch.object(frappe.db, "rollback"):
			html = self.open_page(session_id=checkout.session_id)
		self.assertIn("Your gift is on its way", html)
		self.assertNotIn(FORM, html)
		self.assertFalse(frappe.db.exists(DONATION, {"missionary": self.missionary}))
		self.log.assert_called_once_with(checkout.name)
