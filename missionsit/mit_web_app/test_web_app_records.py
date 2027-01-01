# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Web App lists: pages and short links keep to safe web addresses, a blocked sender's message
is spam, a confirmed subscription joins the missionary's mailing list, a story needs consent, a gallery
needs a photo, a match and a fundraiser follow the gifts to their campaign, the settings carry the new
switches, the menu has three groups of five lists, a missionary reaches only their own web app records, and
a profile page in the desk is only for its missionary and admins."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_web_app.page.web_app.web_app import get_attention, get_home
from missionsit.patches import give_subscribers_email_consent

P = "Mit Web App "
CAMPAIGN, MESSAGE, SUBSCRIPTION = P + "Campaign", P + "Contact Message", P + "Subscription"
FUNDRAISER, DONATION = P + "Fundraiser", "Mit Stewardship Donation"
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


def give(missionary: str, campaign: str | None, amount: float, **fields):
	supporter = make(
		{"doctype": "Mit Contacts Supporter", "full_name": "Web Giver", "missionary": missionary}
	)
	return make(
		{
			"doctype": DONATION,
			"supporter": supporter.name,
			"missionary": missionary,
			"amount": amount,
			"donation_date": today(),
			"campaign": campaign,
			**fields,
		}
	)


def make_fundraiser(campaign: str, name: str, **fields):
	return make({"doctype": FUNDRAISER, "campaign": campaign, "fundraiser_name": name, **fields})


class TestWebAppRecords(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_a_missionary_edits_the_profile_page_that_an_admin_made(self):
		user, missionary = make_missionary("profile-edit")
		_other_user, other = make_missionary("profile-edit-other")
		page = {"doctype": P + "Missionary Profile Page", "page_title": "Web Page"}
		mine, theirs = make({**page, "missionary": missionary}), make({**page, "missionary": other})
		frappe.set_user(user)
		doc = frappe.get_doc(mine.doctype, mine.name)
		doc.update({"headline": "Serving in Crete", "is_published": 1}).save()
		self.assertEqual(frappe.db.get_value(mine.doctype, mine.name, "headline"), "Serving in Crete")
		theirs = frappe.get_doc(theirs.doctype, theirs.name)
		self.assertRaises(frappe.PermissionError, theirs.save)
		frappe.set_user("Administrator")
		frappe.delete_doc(theirs.doctype, theirs.name)
		frappe.set_user(user)
		doc.missionary = other
		self.assertRaises(frappe.PermissionError, doc.save)
		self.assertRaises(frappe.PermissionError, frappe.get_doc({**page, "missionary": other}).insert)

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

	def test_a_reader_who_says_no_gets_no_more_emails(self):
		"""Also when they say so before they confirm, and when two supporters share the address."""
		_, missionary = make_missionary("web-no")
		reader = {"missionary": missionary, "email": "shared-reader@example.com"}
		for full_name in ("Ann Reader", "Bob Reader"):
			make({"doctype": "Mit Contacts Supporter", **reader, "full_name": full_name, "consent_email": 1})
		sub = make({"doctype": SUBSCRIPTION, **reader, "full_name": "Ann Reader"})

		def count_consents() -> int:
			return frappe.db.count("Mit Contacts Supporter", {**reader, "consent_email": 1})

		self.assertEqual(count_consents(), 2)
		sub.unsubscribe()
		self.assertEqual(count_consents(), 0)
		sub.reload()
		sub.confirm()
		self.assertEqual((count_consents(), sub.unsubscribed_on), (1, None))
		sub.reload()
		sub.unsubscribe()
		self.assertEqual(count_consents(), 0)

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
		update = make({"doctype": P + "Campaign Update", "campaign": campaign, "update_title": "Halfway"})
		self.assertEqual((update.missionary, update.raised_when_posted), (missionary, 200))

	def test_campaign_and_match_follow_changed_gifts(self):
		_, missionary = make_missionary("web-total")
		first, second = (make_campaign(missionary, f"Web total {n}") for n in ("one", "two"))
		match = make(
			{
				"doctype": P + "Campaign Match",
				"campaign": first,
				"matcher_name": "A friend",
				"cap": 100,
				"starts_on": add_days(today(), -1),
			}
		)

		def totals() -> tuple:
			return tuple(frappe.db.get_value(CAMPAIGN, name, "amount_raised") for name in (first, second))

		gift = give(missionary, first, 100)
		give(missionary, first, 10)
		self.assertEqual(totals(), (110, 0))
		match.reload()
		self.assertEqual(match.status, "Met")
		gift.amount = 40
		gift.save()
		self.assertEqual(totals(), (50, 0))
		match.reload()
		self.assertEqual((match.matched_so_far, match.status), (50, "Matching"))
		gift.campaign = second
		gift.save()
		self.assertEqual(totals(), (10, 40))
		gift.delete()
		self.assertEqual(totals(), (10, 0))
		gift = give(missionary, second, 25)
		gift.campaign = None
		gift.save()
		self.assertEqual(totals(), (10, 0))

	def raised(self, fundraiser) -> tuple:
		return frappe.db.get_value(FUNDRAISER, fundraiser.name, ["amount_raised", "gift_count"])

	def test_fundraiser_follows_its_gifts(self):
		_, missionary = make_missionary("web-fund")
		plain = make_campaign(missionary, "Web fund plain")
		self.assertRaises(frappe.ValidationError, make_fundraiser, plain, "Nobody")
		campaign = make_campaign(missionary, "Web fund run", "Peer-to-Peer")
		first, second = make_fundraiser(campaign, "The runners"), make_fundraiser(campaign, "The class")
		self.assertEqual(
			(first.missionary, first.status, self.raised(first)), (missionary, "Waiting", (0, 0))
		)
		gift = give(missionary, None, 40, fundraiser=first.name)
		self.assertEqual(gift.campaign, campaign)
		give(missionary, campaign, 10, fundraiser=first.name)
		self.assertEqual(self.raised(first), (50, 2))
		self.assertEqual(frappe.db.get_value(CAMPAIGN, campaign, "amount_raised"), 50)
		gift.amount = 60
		gift.save()
		self.assertEqual(self.raised(first), (70, 2))
		gift.fundraiser = second.name
		gift.save()
		self.assertEqual((self.raised(first), self.raised(second)), ((10, 1), (60, 1)))
		gift.delete()
		self.assertEqual(self.raised(second), (0, 0))
		other = make_campaign(missionary, "Web fund other", "Peer-to-Peer")
		self.assertRaises(frappe.ValidationError, give, missionary, other, 5, fundraiser=first.name)
		first.reload()
		first.campaign = other
		self.assertRaises(frappe.ValidationError, first.save)

	def test_missionary_reaches_only_their_own_fundraisers(self):
		user, missionary = make_missionary("web-fund-own")
		_, other = make_missionary("web-fund-other")
		mine = make_campaign(missionary, "Web fund mine", "Peer-to-Peer")
		theirs = make_campaign(other, "Web fund theirs", "Peer-to-Peer")
		hidden = make_fundraiser(theirs, "Their friends")
		self.assertRaises(frappe.PermissionError, give, missionary, None, 5, fundraiser=hidden.name)
		frappe.set_user(user)
		values = {"doctype": FUNDRAISER, "fundraiser_name": "A friend"}
		own = frappe.get_doc({**values, "campaign": mine}).insert()
		names = frappe.get_list(FUNDRAISER, filters={"name": ["in", [own.name, hidden.name]]}, pluck="name")
		self.assertEqual(names, [own.name])
		self.assertFalse(frappe.has_permission(FUNDRAISER, "read", hidden.name))
		self.assertRaises(frappe.PermissionError, frappe.get_doc({**values, "campaign": theirs}).insert)

	def test_home_lists_who_raises_and_matches(self):
		user, missionary = make_missionary("web-fund-home")
		campaign = make_campaign(missionary, "Web fund home", "Peer-to-Peer")
		make_fundraiser(campaign, "Still waiting")
		less, more = (make_fundraiser(campaign, name, status="Active") for name in ("Less", "More"))
		give(missionary, None, 5, fundraiser=less.name)
		give(missionary, None, 9, fundraiser=more.name)
		matching = make_campaign(missionary, "Web match home")
		for name, status in (("Paid", "Paid"), ("Open", "Promised")):
			make(
				{
					"doctype": P + "Campaign Match",
					"campaign": matching,
					"matcher_name": name,
					"cap": 50,
					"status": status,
				}
			)
		frappe.set_user(user)
		waiting = {row["doctype"]: row["count"] for row in get_attention() if row}
		self.assertEqual(waiting[FUNDRAISER], 1)
		sections = {section["key"]: section.get("rows") for section in get_home()["sections"]}
		self.assertEqual(
			[(row["title"], row["value"]) for row in sections["fundraisers"]], [("More", 9), ("Less", 5)]
		)
		self.assertEqual([row["title"] for row in sections["matches"]], ["Open"])

	def test_menu_has_three_groups_of_five(self):
		groups = {}
		for item in frappe.get_doc("Sidebar", "Web App").items:
			if item.type == "Section Break":
				groups[item.label] = links = []
			elif groups:
				links.append(item.link_to)
		self.assertEqual(list(groups), ["Fundraising", "From the Field", "Site and Visitors"])
		self.assertEqual([len(links) for links in groups.values()], [5, 5, 5])
		self.assertIn(FUNDRAISER, groups["Fundraising"])

	def test_settings_carry_the_new_switches(self):
		from missionsit.api.web import get_site
		from missionsit.mit_web_app.page.web_app.web_app import set_switch

		set_switch("enable_contact_form", 0)
		self.assertFalse(get_site()["enable_contact_form"])
		set_switch("enable_contact_form", 1)
		site = get_site()
		self.assertTrue(site["enable_contact_form"] and site["enable_subscriptions"])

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

	def test_a_profile_page_is_only_for_its_missionary(self):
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

		self.assertFalse(frappe.has_permission(P + "Missionary Profile Page", "read", user=member))
		for reader, listed, opened in ((user, [own], [own]),):
			with self.subTest(reader=reader):
				frappe.set_user(reader)
				pages = [own, hidden, published]
				self.assertEqual(
					frappe.get_list(
						P + "Missionary Profile Page",
						filters={"name": ["in", pages]},
						pluck="name",
						order_by="name",
					),
					sorted(listed),
				)
				self.assertEqual(
					[p for p in pages if frappe.has_permission(P + "Missionary Profile Page", "read", p)],
					opened,
				)
