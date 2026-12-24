# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Web App lists: pages and short links keep to safe web addresses, a blocked sender's message
is spam, a confirmed subscription joins the missionary's mailing list, a story needs consent, a gallery
needs a photo, a match follows the gifts to its campaign, the settings carry the new switches, a
missionary reaches only their own web app records, and a profile page stays closed until it is published."""

from unittest.mock import patch

import frappe
from frappe.client import set_value
from frappe.model.document import Document
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.api.web import get_missionaries
from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_web_app.page.web_app import web_app
from missionsit.patches import (
	give_subscribers_email_consent,
	move_pages_to_free_addresses,
	point_short_links_at_campaign_pages,
)
from missionsit.test_tentmaker_scope import make_user
from missionsit.www import go

P = "Mit Web App "
CAMPAIGN, MESSAGE, SUBSCRIPTION = P + "Campaign", P + "Contact Message", P + "Subscription"
UPDATE = P + "Campaign Update"
LIST_MEMBER = "Mit Correspondence Mailing List Member"


def make_campaign(missionary: str, name: str, campaign_type: str = "Matching") -> str:
	return make(
		{
			"doctype": CAMPAIGN,
			"campaign_name": name,
			"missionary": missionary,
			"campaign_type": campaign_type,
			"status": "Active",
			"goal_amount": 1000,
		}
	).name


def give(missionary: str, campaign: str, amount: float) -> None:
	supporter = make(
		{"doctype": "Mit Contacts Supporter", "full_name": "Web Giver", "missionary": missionary}
	)
	make(
		{
			"doctype": "Mit Stewardship Donation",
			"supporter": supporter.name,
			"missionary": missionary,
			"amount": amount,
			"donation_date": today(),
			"campaign": campaign,
		}
	)


def roll_back_settings(test: IntegrationTestCase) -> None:
	"""Undo what one test changes in the settings, in the database and in the cache."""
	test.addCleanup(frappe.clear_cache)
	test.addCleanup(frappe.db.rollback)


class TestWebAppRecords(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_page_and_short_link_keep_to_safe_addresses(self):
		page = make(
			{"doctype": P + "Page", "page_title": "Our Story", "route": " /Our Story/ ", "is_published": 1}
		)
		self.assertEqual(
			(page.route, page.path, str(page.published_on)), ("our-story", "/missions/our-story", today())
		)
		for route in ("give", "bad/route!"):
			self.assertRaises(
				frappe.ValidationError, make, {"doctype": P + "Page", "page_title": "X", "route": route}
			)
		menu = make(
			{
				"doctype": P + "Menu Link",
				"label": "Story",
				"link_to": "Page",
				"page": page.name,
				"url": "https://x.example",
			}
		)
		self.assertEqual((menu.url, menu.target), (None, "/missions/our-story"))
		link = make({"doctype": P + "Short Link", "slug": "Our-Story", "link_to": "Page", "page": page.name})
		self.assertEqual((link.name, link.target), ("our-story", "/missions/our-story"))
		frappe.db.set_value(link.doctype, link.name, "clicks", 7, update_modified=False)
		link.save()
		self.assertEqual(link.clicks, 7, "clicks while the form was open are kept")

	def test_a_short_link_follows_a_changed_address_and_counts_every_click(self):
		_, missionary = make_missionary("web-short")
		profile = make(
			{"doctype": P + "Missionary Profile Page", "page_title": "Web Short", "missionary": missionary}
		)
		link = make(
			{
				"doctype": P + "Short Link",
				"slug": "web-short",
				"link_to": "Missionary Profile",
				"profile_page": profile.name,
			}
		)
		profile.route = "web-moved"
		profile.save()
		self.addCleanup(frappe.local.form_dict.pop, "slug", None)
		frappe.local.form_dict.slug = "web-short"
		with patch.object(frappe.db, "commit"):
			for _click in range(2):
				self.assertRaises(frappe.Redirect, go.get_context, frappe._dict())
		self.assertEqual(frappe.local.flags.redirect_location, "/missions/missionaries/web-moved")
		self.assertEqual(frappe.db.get_value(link.doctype, link.name, "clicks"), 2)
		frappe.db.set_value(link.doctype, link.name, "is_active", 0)
		self.assertRaises(frappe.PageDoesNotExistError, go.get_context, frappe._dict())

	def test_a_short_link_to_a_campaign_opens_its_page(self):
		_, missionary = make_missionary("web-short-campaign")
		campaign = make_campaign(missionary, "Web Short Campaign")
		# Before campaigns had numbers, the name was the ID.
		old = frappe.rename_doc(CAMPAIGN, campaign, "선교 Bibles/50% off? " * 6)
		link = make(
			{
				"doctype": P + "Short Link",
				"slug": "web-campaign",
				"link_to": "Campaign",
				"campaign": old,
			}
		)
		start = "/missions/campaigns/%EC%84%A0%EA%B5%90%20Bibles%2F50%25%20off%3F%20"
		self.assertTrue(link.target.startswith(start), link.target)
		link.db_set("target", "/missions/give#campaigns")
		modified = link.modified
		point_short_links_at_campaign_pages.execute()
		link.reload()
		self.assertTrue(link.target.startswith(start))
		self.assertEqual(str(link.modified), str(modified))

	def test_each_profile_page_has_a_web_address_of_its_own(self):
		def make_page(number: int, title: str, route: str | None = None):
			_, missionary = make_missionary(f"web-route-{number}")
			page = {"doctype": P + "Missionary Profile Page", "page_title": title, "missionary": missionary}
			return make({**page, "route": route})

		first = make_page(1, "José Núñez Route")
		self.assertEqual(first.route, "jose-nunez-route")
		self.assertEqual(make_page(2, "José Núñez Route").route, "jose-nunez-route-2")
		self.assertEqual(make_page(3, "Typed", " Jose Route/ ").route, "jose-route")
		self.assertFalse(make_page(4, "선교사").route)
		self.assertRaises(frappe.ValidationError, make_page, 5, "Same", "jose-nunez-route")
		self.assertRaises(frappe.ValidationError, make_page, 6, "Signs", "has space/&")
		frappe.db.set_value(first.doctype, first.name, "route", "missionaries/José")
		first.reload()
		first.headline = "An older address stays"
		first.save()
		self.assertEqual(first.route, "missionaries/José")

	def test_a_page_moves_off_the_addresses_of_the_forms(self):
		page = make({"doctype": P + "Page", "page_title": "Web Contact", "route": "web-contact"})
		frappe.db.delete(page.doctype, {"route": ["in", ["contact", "contact-page"]]})
		frappe.db.set_value(page.doctype, page.name, "route", "contact")
		for _run in range(2):
			move_pages_to_free_addresses.execute()
			self.assertEqual(frappe.db.get_value(page.doctype, page.name, "route"), "contact-page")

	def test_blocked_sender_message_is_spam(self):
		self.assertRaises(
			frappe.ValidationError, make, {"doctype": P + "Blocked Sender", "sender": "nonsense"}
		)
		blocked = make({"doctype": P + "Blocked Sender", "sender": "@Junk.Example"})
		self.assertEqual(blocked.sender, "@junk.example")
		message = make(
			{"doctype": MESSAGE, "sender_name": "Junk", "email": "a@junk.example", "message": "Buy"}
		)
		self.assertEqual((message.is_spam, message.status), (1, "Closed"))
		self.assertEqual(frappe.db.get_value(P + "Blocked Sender", blocked.name, "refused"), 1)
		blocked.save()
		self.assertEqual(blocked.refused, 1, "a message refused while the form was open is counted")
		fine = make(
			{"doctype": MESSAGE, "sender_name": "Friend", "email": "f@ok.example", "message": "Hello"}
		)
		self.assertEqual((fine.is_spam, fine.status), (0, "New"))

	def test_confirmed_subscription_joins_the_mailing_list(self):
		_, missionary = make_missionary("web-subscribe")
		sub = make(
			{
				"doctype": SUBSCRIPTION,
				"missionary": missionary,
				"full_name": "Ann Reader",
				"email": "Ann@Example.com",
			}
		)
		self.assertEqual(
			(sub.status, sub.email, len(sub.subscription_key)), ("Pending", "ann@example.com", 24)
		)
		self.assertRaises(
			frappe.ValidationError,
			make,
			{
				"doctype": SUBSCRIPTION,
				"missionary": missionary,
				"full_name": "Ann",
				"email": "ann@example.com",
			},
		)
		sub.confirm()
		sub.reload()
		self.assertTrue(sub.confirmed_on and sub.supporter and sub.mailing_list)
		self.assertEqual(
			frappe.db.get_value("Mit Contacts Supporter", sub.supporter, "email"), "ann@example.com"
		)
		mailing_list = sub.mailing_list
		member = {"parent": mailing_list, "supporter": sub.supporter}
		self.assertTrue(frappe.db.exists(LIST_MEMBER, member))
		campaign = make(
			{
				"doctype": "Mit Correspondence Email Campaign",
				"title": "Spring news",
				"missionary": missionary,
				"mailing_list": mailing_list,
			}
		)
		self.assertEqual(campaign._collect_recipients(), ["ann@example.com"])
		sub.unsubscribe()
		self.assertFalse(frappe.db.exists(LIST_MEMBER, member))
		self.assertEqual(campaign._collect_recipients(), [])
		campaign.mailing_list = None
		self.assertEqual(campaign._collect_recipients(), [], "no email to all supporters either")
		sub.reload()
		sub.confirm()
		sub.delete()
		self.assertFalse(frappe.db.exists(LIST_MEMBER, member))

	def test_a_known_supporter_who_subscribes_gives_email_consent(self):
		_, missionary = make_missionary("web-known")
		known = make(
			{
				"doctype": "Mit Contacts Supporter",
				"full_name": "Known Reader",
				"email": "known-reader@example.com",
				"missionary": missionary,
			}
		)
		sub = make(
			{
				"doctype": SUBSCRIPTION,
				"missionary": missionary,
				"full_name": "K. Reader",
				"email": known.email,
				"status": "Confirmed",
			}
		)
		self.assertEqual(sub.supporter, known.name)
		known.reload()
		self.assertEqual((known.consent_email, str(known.consent_email_date)), (1, today()))
		# Before Email Consent came with a subscription, only the patch gives it to a confirmed reader.
		known.db_set({"consent_email": 0, "consent_email_date": None})
		give_subscribers_email_consent.execute()
		known.reload()
		self.assertEqual((known.consent_email, str(known.consent_email_date)), (1, today()))
		known.db_set("consent_email", 0)
		give_subscribers_email_consent.execute()
		self.assertFalse(frappe.db.get_value(known.doctype, known.name, "consent_email"))

	def test_story_needs_consent_and_gallery_needs_a_photo(self):
		_, missionary = make_missionary("web-story")
		_, other = make_missionary("web-story-other")
		story = {
			"doctype": P + "Story",
			"missionary": missionary,
			"story_title": "A visit",
			"is_published": 1,
		}
		self.assertRaises(frappe.ValidationError, make, story)
		self.assertTrue(make({**story, "has_consent": 1}).name)
		project = make(
			{"doctype": "Mit Outreach Project", "project_name": "Theirs", "missionary": other}
		).name
		self.assertRaises(frappe.PermissionError, make, {**story, "has_consent": 1, "project": project})
		gallery = {
			"doctype": P + "Gallery",
			"missionary": missionary,
			"gallery_title": "Field",
			"is_published": 1,
		}
		self.assertRaises(frappe.ValidationError, make, gallery)
		done = make({**gallery, "photos": [{"image": "/files/a.jpg"}, {"image": "/files/b.jpg"}]})
		self.assertEqual((done.photo_count, done.cover_image), (2, "/files/a.jpg"))

	def test_match_follows_the_gifts_to_its_campaign(self):
		_, missionary = make_missionary("web-match")
		plain = make_campaign(missionary, "Web plain campaign", "Special Project")
		match = {"doctype": P + "Campaign Match", "matcher_name": "A friend", "cap": 300, "match_ratio": 2}
		self.assertRaises(frappe.ValidationError, make, {**match, "campaign": plain})
		campaign = make_campaign(missionary, "Web matching campaign")
		doc = make({**match, "campaign": campaign, "starts_on": add_days(today(), -1)})
		self.assertEqual((doc.missionary, doc.matched_so_far, doc.status), (missionary, 0, "Promised"))
		give(missionary, campaign, 100)
		doc.reload()
		self.assertEqual((doc.matched_so_far, doc.status), (200, "Matching"))
		give(missionary, campaign, 100)
		doc.reload()
		self.assertEqual((doc.matched_so_far, doc.status), (300, "Met"))
		doc.db_set("status", "Paid")
		self.assertEqual(make(frappe.copy_doc(doc, ignore_no_copy=False)).status, "Met")
		update = make({"doctype": P + "Campaign Update", "campaign": campaign, "update_title": "Halfway"})
		self.assertEqual((update.missionary, update.raised_when_posted), (missionary, 200))

	def test_a_campaign_update_changes_through_the_api(self):
		_, missionary = make_missionary("web-update")
		update = {
			"doctype": UPDATE,
			"campaign": make_campaign(missionary, "Web news"),
			"update_title": "News",
		}
		name = make({**update, "update_text": "<p>Half way</p>"}).name
		set_value(UPDATE, name, {"update_text": "<p>There</p>", "is_published": 0})
		self.assertEqual(
			frappe.db.get_value(UPDATE, name, ["update_text", "is_published"]), ("<p>There</p>", 0)
		)

	def test_no_field_hides_a_method_of_a_record(self):
		modules = frappe.get_all("Module Def", filters={"app_name": "missionsit"}, pluck="name")
		for doctype in frappe.get_all("DocType", filters={"module": ["in", modules]}, pluck="name"):
			hidden = [f.fieldname for f in frappe.get_meta(doctype).fields if hasattr(Document, f.fieldname)]
			self.assertEqual(hidden, [], doctype)

	def test_settings_carry_the_new_switches(self):
		from missionsit.api.web import get_site
		from missionsit.mit_web_app.page.web_app.web_app import set_switch

		roll_back_settings(self)
		set_switch("enable_contact_form", 0)
		self.assertFalse(get_site()["enable_contact_form"])
		set_switch("enable_contact_form", 1)
		site = get_site()
		self.assertTrue(site["enable_contact_form"] and site["enable_subscriptions"])

	def test_the_signup_switch_opens_and_closes_signups(self):
		from missionsit.api.web import get_site
		from missionsit.mit_web_app.page.web_app.web_app import get_home, set_switch

		def close_signups(closed: int) -> None:
			frappe.db.set_single_value("Website Settings", "disable_signup", closed)

		def shown() -> tuple[bool, bool]:
			switches = next(s for s in get_home()["sections"] if s["key"] == "switches")
			on = next(row["on"] for row in switches["rows"] if row["field"] == "enable_signups")
			return on, get_site()["enable_signups"]

		def is_closed() -> int:
			return frappe.db.get_single_value("Website Settings", "disable_signup")

		roll_back_settings(self)
		close_signups(1)
		self.assertEqual(shown(), (False, False))
		settings = frappe.get_doc("Mit Configs Web App Settings")
		settings.update({"portal_title": "Our Missions"}).save()
		self.assertEqual(is_closed(), 1, "another setting does not open signups")
		self.assertTrue(set_switch("enable_signups", 1)["on"])
		self.assertEqual((is_closed(), *shown()), (0, True, True))
		self.assertFalse(set_switch("enable_signups", 0)["on"])
		self.assertEqual((is_closed(), *shown()), (1, False, False))
		# frappe.client.set_value gets the value as text.
		for sent, closed in (("0", 1), ("1", 0), ("0", 1)):
			settings = frappe.get_doc("Mit Configs Web App Settings")
			settings.update({"enable_signups": sent}).save()
			self.assertEqual(is_closed(), closed, sent)

	def test_the_home_counts_the_profile_pages_that_the_reader_looks_after(self):
		from missionsit.mit_web_app.page.web_app.web_app import get_home

		def shown() -> tuple:
			home = get_home()
			stat = next(row for row in home["stats"] if row["doctype"] == P + "Missionary Profile Page")
			label = "Published profiles without a photo"
			photo = next((row["count"] for row in home["attention"] if row["label"] == label), None)
			return stat["value"], stat["hint"], photo

		user, missionary = make_missionary("web-home")
		_, other = make_missionary("web-home-other")
		page = {"doctype": P + "Missionary Profile Page", "page_title": "Web Home", "is_published": 1}
		make({**page, "missionary": other})
		frappe.set_user(user)
		self.assertEqual(shown(), (0, "of 1 missionary", 0))
		frappe.set_user("Administrator")
		make({**page, "missionary": missionary})
		frappe.set_user(user)
		self.assertEqual(shown(), (1, "of 1 missionary", 1))
		# Someone who opens no profile page is told nothing about them.
		frappe.set_user(make_user("web-home-leader@example.com", "Trip Leader"))
		doctypes = [row["doctype"] for row in get_home()["stats"]]
		self.assertNotIn(P + "Missionary Profile Page", doctypes)

	def test_missionary_reaches_only_their_own_web_app_records(self):
		user, missionary = make_missionary("web-own")
		_, other = make_missionary("web-own-other")
		mine = make(
			{
				"doctype": MESSAGE,
				"missionary": missionary,
				"sender_name": "A",
				"email": "a@x.example",
				"message": "Hi",
			}
		)
		theirs = make(
			{
				"doctype": MESSAGE,
				"missionary": other,
				"sender_name": "B",
				"email": "b@x.example",
				"message": "Hi",
			}
		)
		mission = make({"doctype": MESSAGE, "sender_name": "C", "email": "c@x.example", "message": "Hi"})
		profile = make(
			{"doctype": P + "Missionary Profile Page", "page_title": "Other", "missionary": other}
		).name
		frappe.set_user(user)
		names = frappe.get_list(
			MESSAGE, filters={"name": ["in", [mine.name, theirs.name, mission.name]]}, pluck="name"
		)
		self.assertEqual(names, [mine.name])
		self.assertFalse(frappe.has_permission(MESSAGE, "read", mission.name))
		link = frappe.get_doc(
			{
				"doctype": P + "Short Link",
				"slug": "web-own-theirs",
				"link_to": "Missionary Profile",
				"profile_page": profile,
			}
		)
		self.assertRaises(frappe.PermissionError, link.insert)

	def test_a_missionary_edits_the_profile_page_that_an_admin_made(self):
		user, missionary = make_missionary("profile-edit")
		_, other = make_missionary("profile-edit-other")
		page = {"doctype": P + "Missionary Profile Page", "page_title": "Web Page"}
		mine = make({**page, "missionary": missionary})
		frappe.set_user(user)
		doc = frappe.get_doc(mine.doctype, mine.name)
		doc.update({"headline": "Serving in Crete", "is_published": 1}).save()
		self.assertEqual(frappe.db.get_value(mine.doctype, mine.name, "headline"), "Serving in Crete")
		self.assertRaises(
			frappe.PermissionError, frappe.get_doc({**page, "missionary": other, "is_published": 1}).insert
		)

	def test_a_profile_page_stays_closed_until_it_is_published(self):
		user, missionary = make_missionary("profile-own")
		_, second = make_missionary("profile-second")
		_, third = make_missionary("profile-third")
		member = make(
			{
				"doctype": "User",
				"email": "profile-member@example.com",
				"first_name": "Member",
				"send_welcome_email": 0,
			}
		).name
		own, hidden, published = (
			make(
				{
					"doctype": P + "Missionary Profile Page",
					"page_title": title,
					"missionary": owner,
					"is_published": is_published,
				}
			).name
			for title, owner, is_published in (
				("Own Draft", missionary, 0),
				("Their Draft", second, 0),
				("Their Page", third, 1),
			)
		)

		pages = [own, hidden, published]
		profile = P + "Missionary Profile Page"
		# A member sees published profiles on the web app, which reads them for them, and lists none.
		frappe.set_user(member)
		self.assertFalse(frappe.has_permission(profile, "read"))
		self.assertRaises(frappe.PermissionError, frappe.get_list, profile)
		self.assertIn(published, [p["name"] for p in get_missionaries()])
		frappe.set_user(user)
		self.assertEqual(frappe.get_list(profile, filters={"name": ["in", pages]}, pluck="name"), [own])
		self.assertEqual([p for p in pages if frappe.has_permission(profile, "read", p)], [own])

	def test_the_home_names_only_switches_that_work(self):
		roll_back_settings(self)
		frappe.db.set_single_value(
			web_app.SETTINGS, {"enable_donations": 1, "enable_subscriptions": 1, "enable_contact_form": 1}
		)
		frappe.clear_document_cache(web_app.SETTINGS, web_app.SETTINGS)

		def get_headline(ready: bool) -> str:
			account = frappe._dict(name="Set up") if ready else None
			with (
				patch.object(web_app, "get_stripe_account", return_value=account),
				patch.object(web_app.EmailAccount, "find_default_outgoing", return_value=account),
			):
				return web_app.get_home()["headline"]

		for label in ("online giving", "update signups"):
			self.assertIn(label, get_headline(ready=True))
			self.assertNotIn(label, get_headline(ready=False))
		self.assertIn("contact form", get_headline(ready=False))
