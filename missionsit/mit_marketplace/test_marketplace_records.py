# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Marketplace lists: who reads requests and shared records, the listing's rating from its
reviews, a need met by an accepted response, an event's places left, and a good that goes only as far as its quantity."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.test_tentmaker_scope import make_user, serve

LISTING = "Mit Marketplace Listing"
REQUEST = "Mit Marketplace Request"
GOOD = "Mit Marketplace Good"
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

	def test_requests_reach_their_missionary_and_provider_only(self):
		provider = make_user("market-provider@example.com", "Church User")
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

		def status() -> str:
			return frappe.db.get_value(need.doctype, need.name, "status")

		self.assertEqual(status(), "Met")
		second = make(
			{
				"doctype": response.doctype,
				"need": need.name,
				"offered_by": "Another church",
				"offer": "A van",
				"status": "Accepted",
			}
		)
		response.status = "Withdrawn"
		response.save()
		self.assertEqual(status(), "Met", "the second offer still stands")
		second.delete()
		self.assertEqual(status(), "Open")

		response.status = "Accepted"
		response.save()
		frappe.db.set_value(need.doctype, need.name, "status", "Closed")
		response.status = "Declined"
		response.save()
		self.assertEqual(status(), "Closed")

	def test_only_the_needs_missionary_or_an_admin_decides_on_an_offer(self):
		asker, missionary = make_missionary("market-decides")
		church = make_user("market-offers@example.com", "Church User")
		admin = make_user("market-decider@example.com", "Marketplace Manager")
		serve(admin, missionary)
		need = make({"doctype": "Mit Marketplace Need", "need_title": "A van", "missionary": missionary})
		offer = {
			"doctype": "Mit Marketplace Response",
			"need": need.name,
			"offered_by": "A church",
			"offer": "Our van",
		}

		def change(user: str, name: str, status: str):
			frappe.set_user(user)
			frappe.get_doc(offer["doctype"], name).update({"status": status}).save()
			frappe.set_user("Administrator")

		frappe.set_user(church)
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc({**offer, "status": "Accepted"}).insert()
		name = frappe.get_doc(offer).insert().name
		for status in ("Accepted", "Declined"):
			self.assertRaises(frappe.PermissionError, change, church, name, status)
		frappe.set_user("Administrator")
		self.assertEqual(frappe.db.get_value(need.doctype, need.name, "status"), "Open")

		for decider in (asker, admin):
			with self.subTest(decider=decider):
				change(decider, name, "Accepted")
				self.assertEqual(frappe.db.get_value(need.doctype, need.name, "status"), "Met")
				change(church, name, "Withdrawn")
				self.assertEqual(frappe.db.get_value(need.doctype, need.name, "status"), "Open")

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

	def test_an_approval_over_the_places_left_gives_a_warning(self):
		_, missionary = make_missionary("market-over")

		def make_event(name: str, capacity: int):
			return make(
				{
					"doctype": "Mit Marketplace Event",
					"event_name": name,
					"start_date": frappe.utils.today(),
					"status": "Open",
					"capacity": capacity,
				}
			)

		def warnings(change) -> list[str]:
			frappe.clear_messages()
			change()
			return [m["message"] for m in frappe.get_message_log() if "more than the places" in m["message"]]

		event, other = make_event("Over dinner", 3), make_event("Other dinner", 9)
		asked = {"doctype": REQUEST, "missionary": missionary, "request_for": "Event", "event": event.name}
		first = make({**asked, "people": 2})
		late = make({**asked, "people": 3})
		first.status = "Approved"
		self.assertEqual(warnings(first.save), [])
		late.status = "Approved"
		self.assertEqual(warnings(late.save), ["This is 2 more than the places left for the event."])
		self.assertEqual(warnings(late.save), [], "nobody was added")

		late.event = other.name
		self.assertEqual(warnings(late.save), [])
		event.reload()
		other.reload()
		self.assertEqual((event.places_left, event.status, other.places_left), (1, "Open", 6))
		late.delete()
		other.reload()
		self.assertEqual(other.places_left, 9)

	def test_a_good_goes_to_as_many_requests_as_there_are(self):
		_, missionary = make_missionary("market-good")

		def ask(good: str, status: str = "Requested"):
			return make(
				{
					"doctype": REQUEST,
					"missionary": missionary,
					"request_for": "Good",
					"good": good,
					"status": status,
				}
			)

		for quantity, approvals in ((None, 1), (1, 1), (2, 2)):
			with self.subTest(quantity=quantity):
				good = make(
					{"doctype": GOOD, "item_name": f"Market Stove {quantity}", "quantity": quantity}
				).name
				approved = [ask(good, "Approved") for _ in range(approvals)]
				late = ask(good)
				late.status = "Approved"
				self.assertRaisesRegex(frappe.ValidationError, "already went to another request", late.save)
				# A request that has it can still be marked used, and one that is cancelled gives it back.
				approved[0].status = "Used"
				approved[0].save()
				approved[0].status = "Cancelled"
				approved[0].save()
				late.reload()
				late.status = "Approved"
				late.save()

	def test_only_the_provider_or_an_admin_answers_a_request(self):
		asker, missionary = make_missionary("market-asker")
		giver, _ = make_missionary("market-giver")
		church = make_user("market-church@example.com", "Church User")
		admin = make_user("market-admin@example.com", "Organization Admin")
		serve(admin, missionary)

		def ask(owner: str, **values):
			good = make({"doctype": GOOD, "item_name": f"Lamp of {owner}"})
			good.db_set("owner", owner)
			frappe.set_user(asker)
			return frappe.get_doc(
				{"doctype": REQUEST, "missionary": missionary, "request_for": "Good", "good": good.name}
				| values
			).insert()

		def change(user: str, name: str, **values):
			frappe.set_user(user)
			frappe.get_doc(REQUEST, name).update(values).save()
			frappe.set_user("Administrator")

		with self.assertRaises(frappe.PermissionError):
			ask(church, status="Approved")
		frappe.set_user("Administrator")

		for provider in (church, giver, admin):
			with self.subTest(provider=provider):
				# An admin answers what somebody else posted.
				name = ask(church if provider == admin else provider).name
				for values in ({"status": "Approved"}, {"status": "Declined"}, {"reply": "Take it"}):
					self.assertRaises(frappe.PermissionError, change, asker, name, **values)
				change(asker, name, message="May I collect it on Friday?")
				if provider != admin:
					frappe.set_user(provider)
					self.assertIn(name, frappe.get_list(REQUEST, pluck="name"))
					self.assertRaises(frappe.PermissionError, change, provider, name, people=9)
				change(provider, name, status="Approved", reply="Come on Friday")
				self.assertRaises(frappe.PermissionError, change, asker, name, people=9)
				change(asker, name, status="Used")
				change(asker, name, status="Cancelled")
				self.assertRaises(frappe.PermissionError, change, asker, name, status="Approved")

	def test_a_missionary_asks_only_in_their_own_name(self):
		asker, _ = make_missionary("market-self")
		_, other = make_missionary("market-named")
		good = make({"doctype": GOOD, "item_name": "Named Lamp"})
		good.db_set("owner", asker)
		frappe.set_user(asker)
		request = {"doctype": REQUEST, "missionary": other, "request_for": "Good", "good": good.name}
		with self.assertRaises(frappe.PermissionError):
			frappe.get_doc({**request, "provider_user": asker}).insert()
