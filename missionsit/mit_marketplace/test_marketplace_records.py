# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Marketplace lists: who reads requests and shared records, the listing's rating from its
reviews, a need met by an accepted response, and an event's places left."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.website.utils import get_home_page

from missionsit.api import web
from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_marketplace.page.marketplace import marketplace
from missionsit.mit_marketplace.page.marketplace.marketplace import get_attention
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


def make_as_user(doc: dict):
	"""Insert *doc* with the session user's own rights, as the form does."""
	return frappe.get_doc(doc).insert()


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

	def test_a_listing_names_its_church_only_while_everyone_may_see_it(self):
		shown = {}
		for title, status, visibility in (
			("Open", "Active", "Public"),
			("Hidden", "Active", "Private"),
			("Gone", "Closed", "Public"),
		):
			church = {"doctype": "Mit Directory Church", "church_name": f"Market {title} Church"}
			church = make({**church, "status": status, "visibility": visibility}).name
			listing = make_listing(f"Market {title}")
			frappe.db.set_value(LISTING, listing, "church", church)
			shown[listing] = f"Market {title} Church" if title == "Open" else None
		frappe.set_user("Guest")
		public = {row["name"]: row["offered_by"] for row in web.get_marketplace()["listings"]}
		frappe.set_user("Administrator")
		home = {row["name"]: row["meta"] for row in marketplace._recent()["rows"]}
		for listing, church in shown.items():
			self.assertEqual(public[listing], church)
			self.assertEqual("Church" in home[listing], bool(church))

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

	def test_a_missionary_reads_the_requests_for_what_they_posted(self):
		poster, _ = make_missionary("market-posts")
		asker, missionary = make_missionary("market-wants")
		bystander, _ = make_missionary("market-bystander")
		for kind, doctype, values in (
			("Listing", LISTING, {"listing_title": "Loft", "listing_type": "Housing", "status": "Active"}),
			("Good", "Mit Marketplace Good", {"item_name": "Desk lamp"}),
			("Event", "Mit Marketplace Event", {"event_name": "Supper", "start_date": "2099-05-01"}),
		):
			posted = make({"doctype": doctype, **values})
			posted.db_set("owner", poster)
			frappe.set_user(asker)
			asked = make_as_user(
				{"doctype": REQUEST, "request_for": kind, kind.lower(): posted.name},
			)
			frappe.set_user(poster)
			self.assertIn(asked.name, frappe.get_list(REQUEST, pluck="name"))
			self.assertTrue(frappe.has_permission(REQUEST, "write", asked.name))
			self.assertIn(
				"Requests for you to answer",
				[row["label"] for row in get_attention() if row and row["count"]],
			)
			frappe.set_user(bystander)
			self.assertNotIn(asked.name, frappe.get_list(REQUEST, pluck="name"))
			self.assertFalse(frappe.has_permission(REQUEST, "read", asked.name))
			# Naming yourself as the provider of a new request does not open another missionary's name.
			forged = {
				"doctype": REQUEST,
				"missionary": missionary,
				"request_for": kind,
				"provider_user": bystander,
			}
			self.assertRaises(frappe.PermissionError, make_as_user, {**forged, kind.lower(): posted.name})
			frappe.set_user("Administrator")

	def test_a_visitors_listing_shows_how_to_reach_them(self):
		_, missionary = make_missionary("market-calls")
		listing = make_listing("Visitor's caravan", owner="Guest")
		frappe.db.set_value(LISTING, listing, {"contact_name": "Ann Visitor", "website": "https://a.example"})
		asked = make(
			{"doctype": REQUEST, "missionary": missionary, "request_for": "Listing", "listing": listing}
		)
		self.assertFalse(asked.provider_user)
		asked.run_method("onload")
		self.assertEqual(asked.get_onload("contact"), "Ann Visitor, https://a.example")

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

	def test_links_show_titles_not_codes(self):
		for doctype in (
			"Mit Marketplace Listing",
			"Mit Marketplace Need",
			"Mit Marketplace Request",
			"Mit Marketplace Review",
			"Mit Marketplace Flag",
			"Mit Prayer Request",
			"Mit Prayer Update",
			"Mit Outreach Activity",
		):
			with self.subTest(doctype=doctype):
				self.assertTrue(frappe.get_meta(doctype).show_title_field_in_link)
