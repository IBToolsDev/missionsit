# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Marketplace lists: who reads requests and shared records, the listing's rating from its
reviews, a need met by an accepted response, and an event's places left."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.website.utils import get_home_page

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.test_tentmaker_scope import make_user

LISTING = "Mit Marketplace Listing"
REQUEST = "Mit Marketplace Request"
REVIEW = "Mit Marketplace Review"


def make_listing(title: str, owner: str = "Administrator") -> str:
	listing = make(
		{"doctype": LISTING, "listing_title": title, "listing_type": "Housing", "status": "Active"}
	)
	listing.db_set("owner", owner)
	return listing.name


class TestMarketplaceRecords(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_church_and_agency_accounts_land_on_the_marketplace(self):
		for key, role in (("church", "Missions Church User"), ("agency", "Agency User")):
			user = make_user(f"market-lands-{key}@example.com", role)
			self.assertEqual(frappe.db.get_value("User", user, "user_type"), "System User")
			frappe.set_user(user)
			frappe.cache.hdel("home_page", user)
			self.assertEqual(get_home_page(), "desk/marketplace")
			self.assertTrue(frappe.has_permission(LISTING, "create"))
			frappe.set_user("Administrator")

	def test_requests_reach_their_missionary_and_provider_only(self):
		provider = make_user("market-provider@example.com", "Missions Church User")
		mine = make_listing("Provider's house", owner=provider)
		other = make_listing("Someone else's house")
		user, missionary = make_missionary("market-asks")
		_, someone = make_missionary("market-other")
		asked = make(
			{"doctype": REQUEST, "missionary": missionary, "request_for": "Listing", "listing": mine}
		)
		elsewhere = make(
			{"doctype": REQUEST, "missionary": someone, "request_for": "Listing", "listing": other}
		)
		self.assertEqual((asked.provider_user, asked.request_title), (provider, "Provider's house"))
		frappe.set_user(provider)
		self.assertEqual(frappe.get_list(REQUEST, pluck="name"), [asked.name])
		self.assertFalse(frappe.has_permission(REQUEST, "read", elsewhere.name))
		frappe.set_user(user)
		self.assertEqual(frappe.get_list(REQUEST, pluck="name"), [asked.name])

	def test_request_keeps_only_what_is_asked_for(self):
		_, missionary = make_missionary("market-keeps")
		listing = make_listing("Kept house")
		with self.assertRaises(frappe.MandatoryError):
			make({"doctype": REQUEST, "missionary": missionary, "request_for": "Good", "listing": listing})

	def test_reviews_are_read_by_every_member_and_rate_the_listing(self):
		user, missionary = make_missionary("market-reviewer")
		other_user, _ = make_missionary("market-reader")
		listing = make_listing("Reviewed house")
		form = frappe.get_doc(LISTING, listing)
		review = make({"doctype": REVIEW, "listing": listing, "missionary": missionary, "rating": 0.8})
		second = make({"doctype": REVIEW, "listing": listing, "missionary": missionary, "rating": 0.4})
		self.assertEqual(frappe.db.get_value(LISTING, listing, ["average_rating", "review_count"]), (0.6, 2))
		form.save()
		self.assertEqual((form.average_rating, form.review_count), (0.6, 2), "a form opened before them")
		second.delete()
		self.assertEqual(frappe.db.get_value(LISTING, listing, ["average_rating", "review_count"]), (0.8, 1))
		frappe.set_user(other_user)
		self.assertTrue(frappe.has_permission(REVIEW, "read", review.name))
		self.assertFalse(frappe.has_permission(REVIEW, "write", review.name))
		frappe.set_user(user)
		self.assertTrue(frappe.has_permission(REVIEW, "write", review.name))

	def test_members_read_only_active_listings(self):
		user, _ = make_missionary("market-browser")
		active = make_listing("Open house")
		waiting = make_listing("House sent from the web")
		frappe.db.set_value(LISTING, waiting, "status", "Pending Review")
		frappe.set_user(user)
		names = frappe.get_list(LISTING, filters={"name": ["in", [active, waiting]]}, pluck="name")
		self.assertEqual(names, [active])
		self.assertTrue(frappe.has_permission(LISTING, "read", active))
		self.assertFalse(frappe.has_permission(LISTING, "read", waiting))

	def test_accepted_response_meets_the_need(self):
		_, missionary = make_missionary("market-need")
		need = make({"doctype": "Mit Marketplace Need", "need_title": "A car", "missionary": missionary})
		response = make(
			{
				"doctype": "Mit Marketplace Response",
				"need": need.name,
				"offered_by": "A church",
				"offer": "A car",
			}
		)
		self.assertEqual(response.missionary, missionary)
		response.status = "Accepted"
		response.save()
		self.assertEqual(frappe.db.get_value(need.doctype, need.name, "status"), "Met")

	def test_event_counts_its_places_left(self):
		_, missionary = make_missionary("market-event")
		event = make(
			{
				"doctype": "Mit Marketplace Event",
				"event_name": "Small dinner",
				"start_date": frappe.utils.today(),
				"status": "Open",
				"capacity": 3,
			}
		)
		make(
			{
				"doctype": REQUEST,
				"missionary": missionary,
				"request_for": "Event",
				"event": event.name,
				"people": 3,
				"status": "Approved",
			}
		)
		event.reload()
		self.assertEqual((event.places_left, event.status), (0, "Full"))
