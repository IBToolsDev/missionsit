# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the names of funds, gift pages and web app campaigns: two missionaries may use the same one, and
every list shows the name in place of the record's number."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import today

from missionsit.api.web import get_portal
from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_overview.page.overview.overview import get_trend
from missionsit.mit_stewardship.page.stewardship import stewardship
from missionsit.mit_stewardship.test_stewardship_records import make_supporter
from missionsit.mit_web_app.page.web_app import web_app
from missionsit.setup import _seed_default_fund

FUND, PAGE = "Mit Stewardship Fund", "Mit Stewardship Donation Page"
CAMPAIGN = "Mit Web App Campaign"


class TestNames(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_two_missionaries_use_the_same_name(self):
		users = [make_missionary(key)[0] for key in ("names-one", "names-two")]
		for doctype, field in ((FUND, "fund_name"), (PAGE, "title"), (CAMPAIGN, "campaign_name")):
			records = []
			for user in users:
				frappe.set_user(user)
				records.append(frappe.get_doc({"doctype": doctype, field: "Christmas at Names"}).insert())
			self.assertNotEqual(records[0].name, records[1].name)
			self.assertTrue(records[0].meta.show_title_field_in_link, doctype)
			if doctype == PAGE:
				self.assertEqual([r.slug for r in records], ["christmas-at-names", "christmas-at-names-1"])

	def test_a_typed_slug_belongs_to_one_page(self):
		missionary = make_missionary("names-slug")[1]
		page = {"doctype": PAGE, "missionary": missionary, "slug": "names-slug"}
		first = make({**page, "title": "First"})
		first.save()
		with self.assertRaisesRegex(frappe.ValidationError, "already uses the slug names-slug"):
			make({**page, "title": "Second"})

	def test_lists_show_the_name(self):
		user, missionary = make_missionary("names-shown")
		page = make({"doctype": PAGE, "title": "Names page", "missionary": missionary}).name
		make(
			{
				"doctype": "Mit Stewardship Donation",
				"supporter": make_supporter(missionary, "Names Giver"),
				"missionary": missionary,
				"fund": make({"doctype": FUND, "fund_name": "Names fund", "missionary": missionary}).name,
				"donation_page": page,
				"amount": 10,
				"donation_date": today(),
			}
		)
		frappe.db.set_value("Mit Contacts Supporter", {"full_name": "Names Giver"}, "email", user)

		frappe.set_user(user)
		sections = {s["key"]: s for s in stewardship.get_home()["sections"]}
		self.assertEqual(sections["recent"]["rows"][0]["meta"], "Names fund")
		self.assertEqual(sections["funds"]["rows"][0]["label"], "Names fund")
		self.assertEqual(get_trend("donations", "fund")["labels"], ["Names fund"])
		gifts = next(s for s in web_app.get_home()["sections"] if s["key"] == "gifts")
		self.assertEqual(gifts["rows"][0]["meta"], "Names page")
		self.assertEqual(get_portal()["donations"][0]["fund"], "Names fund")

	def test_the_shared_fund_is_made_once(self):
		shared = {"fund_name": "General Support", "missionary": ["is", "not set"]}
		frappe.db.delete(FUND, shared)
		missionary = make_missionary("names-shared")[1]
		make({"doctype": FUND, "fund_name": "General Support", "missionary": missionary})
		for _ in range(2):
			_seed_default_fund()
			self.assertEqual(frappe.db.count(FUND, shared), 1)
