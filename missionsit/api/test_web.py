# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for what visitors send in through the web app: the country they give, the notes for the reviewer,
who sees how to reach the person behind a Marketplace listing, what a donor reads in the Member Portal, and
what a visitor reads of a missionary's stories, photos and endorsements, and of a campaign."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.api import portal, web
from missionsit.mit_deputation.test_deputation_log import make, make_missionary
from missionsit.mit_web_app.page.web_app import web_app
from missionsit.patches import name_supporters_on_gifts
from missionsit.test_tentmaker_scope import make_user
from missionsit.www import missions
from missionsit.www.apply import submit_application

CHURCH = "Mit Directory Church"
SUBMISSION = "Mit Directory Church Submission"
LISTING = "Mit Marketplace Listing"
PRAYER = "Mit Prayer Request"
APPLICATION = "Mit Trips Application"
DONATION = "Mit Stewardship Donation"
INTERACTION = "Mit Correspondence Interaction"
MISSIONARY = "Mit Directory Missionaries"
MAILING_LIST = "Mit Correspondence Mailing List"
PROFILE = "Mit Web App Missionary Profile Page"
STORY = "Mit Web App Story"
GALLERY = "Mit Web App Gallery"
ENDORSEMENT = "Mit Web App Endorsement"
CAMPAIGN = "Mit Web App Campaign"
GIFT_PAGE = "Mit Stewardship Donation Page"


def use_default(test: IntegrationTestCase, key: str, value: str) -> None:
	"""Make *value* the site's own country or currency for one test, which must roll back."""
	test.addCleanup(frappe.clear_cache)
	test.addCleanup(frappe.db.rollback)
	frappe.db.set_default(key, value)
	frappe.clear_cache()


def use_country(test: IntegrationTestCase, country: str) -> None:
	use_default(test, "country", country)


def make_member(email: str) -> str:
	"""A user of the website with no role of this app."""
	user = {"doctype": "User", "email": email, "first_name": "Member", "send_welcome_email": 0}
	return make({**user, "user_type": "Website User"}).name


def make_published(key: str) -> tuple[str, str]:
	"""A missionary with a published profile, and the web address of the profile."""
	_, missionary = make_missionary(key)
	page = {"doctype": PROFILE, "page_title": f"Web {key}", "missionary": missionary, "is_published": 1}
	return missionary, make(page).route


class TestWeb(IntegrationTestCase):
	def setUp(self):
		use_country(self, "United States")
		self.addCleanup(frappe.set_user, "Administrator")

	def submit_church(self, name: str, country: str | None):
		frappe.set_user("Guest")
		web.submit_churches([{"church_name": name, "country": country}])
		frappe.set_user("Administrator")
		return frappe.get_doc(SUBMISSION, {"church_name": name})

	def submit_listing(self, title: str, **values):
		frappe.set_user("Guest")
		with patch.object(web, "_portal_on", return_value=True):
			web.submit_listing(
				{"listing_title": title, "description": "A room", "phone": "555-0100", **values},
				submitter_name="Sam Sender",
				submitter_email="web-sender@example.com",
			)
		frappe.set_user("Administrator")
		return frappe.get_doc(LISTING, {"listing_title": title})

	def test_a_country_in_another_spelling_is_found(self):
		self.assertEqual(self.submit_listing("Web Leeds Room", country="England").country, "United Kingdom")
		submission = self.submit_church("Web Pyongyang Church", "North Korea")
		self.assertEqual(submission.country, "Korea, Democratic Peoples Republic of")
		submission.status = "Approved"
		submission.save()
		church = frappe.db.get_value(SUBMISSION, submission.name, "church")
		self.assertEqual(frappe.db.get_value(CHURCH, church, "visibility"), "Private")

	def test_no_country_or_an_unknown_one_stays_empty(self):
		for number, country in enumerate((None, "Atlantis")):
			listing = self.submit_listing(f"Web Room {number}", country=country, city="Leeds")
			submission = self.submit_church(f"Web Church {number}", country)
			note = f"Country given: {country}" if country else None
			for doc in (listing, submission):
				self.assertFalse(doc.country)
				self.assertEqual(doc.review_notes, note)

	def test_a_church_needs_a_country_to_be_approved(self):
		submission = self.submit_church("Web Nowhere Church", "Atlantis")
		submission.status = "Approved"
		self.assertRaises(frappe.ValidationError, submission.save)
		submission.reload()
		submission.update({"status": "Approved", "country": "Vietnam"})
		submission.save()
		church = frappe.db.get_value(SUBMISSION, submission.name, "church")
		self.assertEqual(
			frappe.db.get_value(CHURCH, church, ["country", "visibility"]), ("Vietnam", "Private")
		)

	def test_a_phone_with_an_extension_goes_to_the_reviewer(self):
		listing = self.submit_listing("Web Extension", phone="555-0100 ext. 12")
		self.assertEqual((listing.phone, listing.review_notes), (None, "Phone given: 555-0100 ext. 12"))

	def test_every_form_drops_what_a_blocked_sender_sends(self):
		blocked = make({"doctype": "Mit Web App Blocked Sender", "sender": "@web-blocked.example"})
		sender = "bad@web-blocked.example"
		trip = make(
			{
				"doctype": "Mit Trips",
				"trip_name": "Web Blocked Trip",
				"destination": "Crete",
				"status": "Open",
				"start_date": frappe.utils.add_days(frappe.utils.today(), 30),
				"end_date": frappe.utils.add_days(frappe.utils.today(), 40),
			}
		)
		counts = [frappe.db.count(doctype) for doctype in (PRAYER, LISTING, SUBMISSION, APPLICATION)]
		frappe.set_user("Guest")
		listing = {"listing_title": "Web Blocked", "description": "A room", "phone": "555-0100"}
		with patch.object(web, "_portal_on", return_value=True):
			answers = [
				web.submit_prayer_request("Web Blocked", submitter_email=sender),
				web.submit_prayer_request("Web Blocked", submitter_email=f"Bad <{sender}>, ok@web.example"),
				web.submit_listing(listing, submitter_email=sender),
				web.submit_listing({**listing, "email": sender}),
				web.submit_churches([{"church_name": "Web Blocked"}], submitter_email=sender),
				submit_application(trip.name, "Web Blocked", sender),
			]
		self.assertEqual(answers, [{"received": 0}] * 6)
		frappe.set_user("Administrator")
		now = [frappe.db.count(doctype) for doctype in (PRAYER, LISTING, SUBMISSION, APPLICATION)]
		self.assertEqual(now, counts)
		self.assertEqual(frappe.db.get_value(blocked.doctype, blocked.name, "refused"), 6)

	def test_a_missionary_asks_for_prayer_as_a_visitor(self):
		user, missionary = make_missionary("web-prayer")
		self.assertEqual(frappe.defaults.get_user_default("missionary", user), missionary)
		frappe.set_user(user)
		with patch.object(web, "_portal_on", return_value=True):
			web.submit_prayer_request("Web Own Prayer")
		frappe.set_user("Administrator")
		request = frappe.get_doc(PRAYER, {"request_title": "Web Own Prayer"})
		self.assertFalse(request.missionary)
		request.wall_status = "Shown"
		request.save()
		frappe.set_user("Guest")
		shown = next(r for r in web.get_prayer_wall()["requests"] if r["name"] == request.name)
		self.assertEqual(shown["from"], {"kind": "visitor", "name": None})

	def test_a_praise_report_keeps_its_paragraphs_and_signs(self):
		_, missionary = make_missionary("web-praise")
		praise = make(
			{
				"doctype": web.PRAISE,
				"praise_title": "Web Praise",
				"missionary": missionary,
				"praise_date": frappe.utils.today(),
				"story": "<p>Tom &amp; <strong>Ann</strong> came to Christ.</p><p>They were baptized.<br>Amen</p>",
				"show_on_wall": 1,
			}
		)
		story = next(p["story"] for p in web._shown_praise() if p["name"] == praise.name)
		self.assertEqual(story, "Tom & Ann came to Christ.\nThey were baptized.\nAmen")

	def test_a_donor_reads_every_gift_of_the_year_in_its_own_currency(self):
		use_default(self, "currency", "USD")
		donor = make_member("web-donor@example.com")
		_, missionary = make_missionary("web-given")
		supporter = make(
			{
				"doctype": "Mit Contacts Supporter",
				"full_name": "Web Donor",
				"email": donor,
				"missionary": missionary,
			}
		)
		today = frappe.utils.getdate()
		gifts = [(1, "USD", today)] * 51 + [(0.25, "", today), (0.5, "USD", today), (300, "GBP", today)]
		gifts += [(90, "USD", today.replace(year=today.year - 1, month=12, day=31))]
		for amount, currency, date in gifts:
			gift = {"amount": amount, "currency": currency, "donation_date": date}
			frappe.get_doc({"doctype": DONATION, "supporter": supporter.name, **gift}).db_insert()
		frappe.set_user(donor)
		self.assertEqual(
			web.get_portal()["given_this_year"],
			[{"currency": "USD", "amount": 51.75}, {"currency": "GBP", "amount": 300}],
		)

	def test_amounts_carry_the_currency_they_are_in(self):
		use_default(self, "currency", "GBP")
		self.assertEqual(web.get_site()["currency"], "GBP")
		_, missionary = make_missionary("web-currency")
		page = make(
			{
				"doctype": "Mit Stewardship Donation Page",
				"title": "Web Currency Page",
				"slug": "web-currency-page",
				"missionary": missionary,
				"currency": "KES",
				"is_active": 1,
			}
		)
		for amount, currency in ((5000, "KES"), (100, "GBP")):
			gift = {"amount": amount, "currency": currency, "donation_date": frappe.utils.today()}
			frappe.get_doc({"doctype": DONATION, "donation_page": page.name, **gift}).db_insert()
		shown = next(p for p in web.get_give()["pages"] if p["name"] == page.name)
		self.assertEqual((shown["raised"], shown["currency"]), (5000, "KES"))
		for amounts, total in (
			(((5000, "KES"), (100, "GBP"), (20, None)), (120, "GBP")),
			# Without a gift in the site's own currency the chart shows the one that most gifts are in.
			(((5000, "KES"), (3000, "KES"), (100, "USD")), (8000, "KES")),
		):
			gifts = [
				frappe._dict(donation_date=frappe.utils.today(), amount=amount, currency=currency)
				for amount, currency in amounts
			]
			with patch.object(web_app.mh, "rows", return_value=gifts):
				trend = web_app._trend()
			self.assertEqual((sum(trend["values"]), trend["currency"]), total)
			self.assertEqual(trend["note"], "1 amount in another currency is not counted.")

	def test_visitors_read_published_pages_only(self):
		page = {"doctype": web.PAGE, "page_title": "Web & Story", "summary": "Who we are"}
		content = "<h2>Story</h2><p>Text</p>"
		page = make({**page, "route": "web-story", "is_published": 1, "content": content})
		frappe.db.set_value(
			page.doctype, page.name, "content", content + "<img src=x onerror=alert(1)><script>x</script>"
		)
		frappe.set_user("Guest")
		shown = web.get_page("web-story")
		self.assertEqual((shown["title"], shown["summary"]), ("Web & Story", "Who we are"))
		self.assertIn(content, shown["content"])
		self.assertNotRegex(shown["content"], "script|onerror")
		self.assertEqual(missions.get_page_tags("web-story").page_title, "Web & Story")
		frappe.db.set_value(page.doctype, page.name, "is_published", 0)
		self.assertRaises(frappe.DoesNotExistError, web.get_page, "web-story")
		self.assertEqual(missions.get_page_tags("web-story"), {})

	def test_a_profile_shows_only_stories_that_are_published_with_consent(self):
		missionary, slug = make_published("web-told")
		story = {"doctype": STORY, "missionary": missionary, "is_published": 1, "has_consent": 1}
		project = {"doctype": "Mit Outreach Project", "project_name": "Web Hidden Project"}
		told = make(
			{
				**story,
				"story_title": "Web Told",
				"summary": "In short",
				"cover_image": "/private/files/web-told.jpg",
				"story": '<p>At length</p><script>alert("x")</script>',
				"project": make({**project, "missionary": missionary}).name,
			}
		)
		earlier = make({**story, "story_title": "Web Earlier", "story_date": "2020-01-01"}).name
		draft = make({**story, "story_title": "Web Draft", "is_published": 0}).name
		withdrawn = make({**story, "story_title": "Web Withdrawn"}).name
		frappe.db.set_value(STORY, withdrawn, "has_consent", 0)

		frappe.set_user("Guest")
		stories = web.get_missionary(slug)["stories"]
		self.assertEqual([s["name"] for s in stories], [told.name, earlier])
		self.assertEqual((stories[0]["title"], stories[0]["summary"]), ("Web Told", "In short"))
		self.assertIsNone(stories[0]["image"], "a private picture would show as a broken one")
		page = web.get_story(told.name)
		self.assertIn("At length", page["content"])
		self.assertNotIn("<script", page["content"])
		self.assertEqual(page["profile"]["slug"], slug)
		self.assertNotIn(told.project, frappe.as_json(page))
		self.assertNotIn("Web Hidden Project", frappe.as_json(page))
		for name in (draft, withdrawn):
			self.assertRaises(frappe.DoesNotExistError, web.get_story, name)

	def test_a_gallery_shows_the_photos_that_a_visitor_can_load(self):
		missionary, slug = make_published("web-photos")
		trip = make(
			{
				"doctype": "Mit Trips",
				"trip_name": "Web Photo Trip",
				"destination": "Crete",
				"missionary": missionary,
				"status": "Open",
				"start_date": frappe.utils.add_days(frappe.utils.today(), 30),
			}
		).name
		gallery = {"doctype": GALLERY, "missionary": missionary, "is_published": 1, "trip": trip}
		photos = [
			{"image": "/private/files/web-scan.jpg"},
			{"image": "/files/web-b.jpg", "caption": "The harbour"},
			{"image": "/files/web-a.jpg"},
		]
		shown = make({**gallery, "gallery_title": "Web Shown", "photos": photos}).name
		make({**gallery, "gallery_title": "Web Private", "photos": photos[:1]})
		draft = make({**gallery, "gallery_title": "Web Draft", "photos": photos, "is_published": 0}).name

		frappe.set_user("Guest")
		cards = web.get_missionary(slug)["galleries"]
		self.assertEqual(
			[(c["name"], c["image"], c["photo_count"]) for c in cards], [(shown, "/files/web-b.jpg", 2)]
		)
		self.assertEqual(
			web.get_gallery(shown)["photos"],
			[
				{"image": "/files/web-b.jpg", "caption": "The harbour"},
				{"image": "/files/web-a.jpg", "caption": None},
			],
		)
		self.assertRaises(frappe.DoesNotExistError, web.get_gallery, draft)
		row = next(t for t in web.get_trips() if t["name"] == trip)
		self.assertEqual([g["name"] for g in row["galleries"]], [shown])

	def test_an_endorsement_shows_once_approved_and_names_only_a_public_church(self):
		missionary, slug = make_published("web-endorsed")
		churches = {
			name: make(
				{
					"doctype": CHURCH,
					"church_name": f"Web {name} Church",
					"country": "United States",
					"status": status,
					"visibility": visibility,
				}
			).name
			for name, status, visibility in (
				("Open", "Active", "Public"),
				("Quiet", "Active", "Private"),
				("Shut", "Closed", "Public"),
			)
		}
		word = {"doctype": ENDORSEMENT, "missionary": missionary, "quote": "Faithful"}
		for name, church in churches.items():
			make({**word, "endorser_name": name, "church": church, "status": "Approved"})
		for status in ("Received", "Hidden"):
			make({**word, "endorser_name": status, "status": status})

		frappe.set_user("Guest")
		shown = web.get_missionary(slug)["endorsements"]
		self.assertEqual(
			{e["endorser_name"]: e["church"] for e in shown},
			{"Open": "Web Open Church", "Quiet": None, "Shut": None},
		)

	def test_what_an_editor_wrote_is_cleaned_wherever_it_shows(self):
		missionary, slug = make_published("web-clean")
		start = frappe.utils.add_days(frappe.utils.today(), 30)
		trip = {"doctype": "Mit Trips", "trip_name": "Web Clean", "destination": "Crete", "status": "Open"}
		trip = make({**trip, "missionary": missionary, "start_date": start}).name
		written = "<p>Text</p><img src=x onerror=alert(1)><script>x</script>"
		page = frappe.db.get_value(PROFILE, {"route": slug})
		frappe.db.set_value(PROFILE, page, "bio", written)
		frappe.db.set_value("Mit Trips", trip, "description", written)
		record = portal.get_record("Mit Trips", trip)
		texts = {
			"trip in the portal": next(
				field["value"]
				for section in record["sections"]
				for field in section["fields"]
				if field["fieldname"] == "description"
			)
		}
		frappe.set_user("Guest")
		texts["trip"] = next(t["description"] for t in web.get_trips() if t["name"] == trip)
		texts["profile"] = web.get_missionary(slug)["profile"]["bio"]
		for place, text in texts.items():
			with self.subTest(place):
				self.assertIn("<p>Text</p>", text)
				self.assertNotRegex(text, "script|onerror")

	def test_nothing_shows_of_a_missionary_without_a_published_profile(self):
		missionary, slug = make_published("web-closed")
		story = {"doctype": STORY, "missionary": missionary, "is_published": 1, "has_consent": 1}
		story = make({**story, "story_title": "Web Closed"}).name
		photos = [{"image": "/files/web-a.jpg"}]
		gallery = {"doctype": GALLERY, "missionary": missionary, "is_published": 1, "photos": photos}
		gallery = make({**gallery, "gallery_title": "Web Closed"}).name

		def get_addresses() -> dict:
			published = next(s for s in web_app.get_home()["sections"] if s["key"] == "published")
			return {row["name"]: row["meta"] for row in published["rows"]}

		self.assertIn(f"/missions/stories/{story}", get_addresses()[story])
		frappe.db.set_value(PROFILE, {"route": slug}, "is_published", 0)
		self.assertIn("waits for a published profile", get_addresses()[story])
		self.assertIn("waits for a published profile", get_addresses()[gallery])
		frappe.set_user("Guest")
		self.assertRaises(frappe.DoesNotExistError, web.get_story, story)
		self.assertRaises(frappe.DoesNotExistError, web.get_gallery, gallery)

	def make_campaign(self, missionary: str | None, name: str, **values) -> str:
		campaign = {"doctype": CAMPAIGN, "campaign_name": name, "status": "Active", "goal_amount": 1000}
		return make({**campaign, "missionary": missionary, **values}).name

	def test_a_campaign_page_shows_its_news_and_matches(self):
		missionary, slug = make_published("web-campaign")
		name = self.make_campaign(
			missionary,
			"Web Bibles",
			campaign_type="Matching",
			description='<p>A Bible for each</p><script>alert("x")</script>',
		)
		supporter = {"doctype": "Mit Contacts Supporter", "full_name": "Web Secret Giver"}
		supporter = make({**supporter, "missionary": missionary}).name
		update = {"doctype": "Mit Web App Campaign Update", "campaign": name}
		for title, posted_on, is_published in (
			("Web Older", "2026-01-01", 1),
			("Web Newer", "2026-02-01", 1),
			("Web Draft", "2026-03-01", 0),
		):
			text = '<p>Printed</p><script>alert("x")</script>'
			values = {"update_title": title, "posted_on": posted_on, "is_published": is_published}
			make({**update, **values, "update_text": text, "image": "/private/files/web-news.jpg"})
		match = {"doctype": "Mit Web App Campaign Match", "campaign": name, "cap": 500, "match_ratio": 0.5}
		make({**match, "matcher_name": "Web Friend", "supporter": supporter, "notes": "Web secret note"})
		make({**match, "matcher_name": "Web Paid", "status": "Paid"})

		frappe.set_user("Guest")
		page = web.get_campaign(name)
		self.assertIn("A Bible for each", page["description"])
		self.assertEqual([u["title"] for u in page["updates"]], ["Web Newer", "Web Older"])
		self.assertIn("Printed", page["updates"][0]["content"])
		self.assertIsNone(page["updates"][0]["image"], "a private picture would show as a broken one")
		self.assertEqual(
			[(m.matcher_name, m.match_ratio, m.cap, m.matched_so_far) for m in page["matches"]],
			[("Web Friend", 0.5, 500, 0)],
		)
		self.assertEqual((page["has_ended"], page["profile"]["slug"]), (False, slug))
		sent = frappe.as_json(page)
		for hidden in ("<script", supporter, "Web Secret Giver", "Web secret note"):
			self.assertNotIn(hidden, sent)

	def test_a_campaign_leaves_the_lists_when_it_ends_and_keeps_its_page(self):
		today = frappe.utils.today()
		names = {
			title: self.make_campaign(None, f"Web {title}", status=status, end_date=end_date)
			for title, status, end_date in (
				("Open", "Active", None),
				("Last Day", "Active", today),
				("Over", "Active", frappe.utils.add_days(today, -1)),
				("Completed", "Completed", None),
				("Cancelled", "Cancelled", None),
				("Draft", "Draft", None),
			)
		}
		frappe.set_user("Guest")
		listed = {c["name"] for c in web.get_give()["campaigns"]}
		self.assertEqual([title for title in names if names[title] in listed], ["Open", "Last Day"])
		ended = {
			title: web.get_campaign(name)["has_ended"] for title, name in names.items() if title != "Draft"
		}
		self.assertEqual(
			ended, {"Open": False, "Last Day": False, "Over": True, "Completed": True, "Cancelled": True}
		)
		self.assertRaises(frappe.DoesNotExistError, web.get_campaign, names["Draft"])
		frappe.set_user("Administrator")
		label = "Active campaigns past their end date"
		waiting = next(row for row in web_app.get_attention() if row and row["label"] == label)
		counted = frappe.get_all(CAMPAIGN, filters=waiting["filters"], pluck="name")
		self.assertEqual([title for title in names if names[title] in counted], ["Over"])

	def test_a_campaign_leads_to_a_gift_page_only_while_a_gift_can_be_given(self):
		missionary, _slug = make_published("web-give")
		name = self.make_campaign(missionary, "Web Give")
		use_default(self, "currency", "USD")
		page = {"doctype": GIFT_PAGE, "missionary": missionary, "is_active": 1}
		make({**page, "title": "Web A Euro", "slug": "web-give-euro", "currency": "EUR"})
		make({**page, "title": "Web B Closed", "slug": "web-give-closed", "currency": "USD", "is_active": 0})
		dollars = make({**page, "title": "Web C Dollar", "slug": "web-give-dollar", "currency": "USD"})
		frappe.set_user("Guest")
		with patch.object(web, "_is_giving_ready", return_value=False):
			self.assertIsNone(web.get_campaign(name)["gift_page"])
		with patch.object(web, "_is_giving_ready", return_value=True):
			self.assertEqual(web.get_campaign(name)["gift_page"], "web-give-dollar")
			frappe.db.set_value(GIFT_PAGE, dollars.name, "is_active", 0)
			self.assertEqual(web.get_campaign(name)["gift_page"], "web-give-euro")
			frappe.db.set_value(CAMPAIGN, name, "status", "Completed")
			self.assertIsNone(web.get_campaign(name)["gift_page"])

	def test_the_menu_has_the_active_links_in_their_order(self):
		page = {"doctype": web.PAGE, "page_title": "Web Menu", "route": "web-menu"}
		page = make({**page, "is_published": 1})
		link = {"doctype": web.MENU_LINK, "link_to": "Address", "url": "https://web.example"}
		make({**link, "label": "Web Second", "position": 902, "open_in_new_tab": 1})
		make({**link, "label": "Web First", "position": 901, "link_to": "Page", "page": page.name})
		make(
			{**link, "label": "Web Foot", "location": "Footer", "link_to": "Site Section", "section": "Trips"}
		)
		make({**link, "label": "Web Off", "is_active": 0})
		unsafe = make({**link, "label": "Web Unsafe"})
		self.assertRaises(frappe.ValidationError, unsafe.update({"url": "javascript:alert(1)"}).save)
		frappe.db.set_value(unsafe.doctype, unsafe.name, "url", "javascript:alert(1)")

		def get_menu(place: str) -> list[tuple]:
			links = web.get_site()["menu"][place]
			return [(x["label"], x["url"], x["new_tab"]) for x in links if x["label"].startswith("Web ")]

		frappe.set_user("Guest")
		second = ("Web Second", "https://web.example", True)
		self.assertEqual(get_menu("header"), [("Web First", "/missions/web-menu", False), second])
		self.assertEqual(get_menu("footer"), [("Web Foot", "/missions/trips", False)])
		frappe.db.set_value(page.doctype, page.name, "is_published", 0)
		self.assertEqual(get_menu("header"), [second])

	def test_an_announcement_shows_between_its_dates(self):
		today = frappe.utils.today()
		yesterday, tomorrow = frappe.utils.add_days(today, -1), frappe.utils.add_days(today, 1)
		for message, starts_on, ends_on, is_active in (
			("Web Today", today, today, 1),
			("Web Open End", yesterday, None, 1),
			("Web Over", yesterday, yesterday, 1),
			("Web Later", tomorrow, None, 1),
			("Web Off", today, None, 0),
		):
			banner = {"message": message, "starts_on": starts_on, "ends_on": ends_on, "is_active": is_active}
			make({"doctype": web.ANNOUNCEMENT, **banner})
		link = {"link_label": "Read", "link_url": "javascript:alert(1)"}
		unsafe = {"doctype": web.ANNOUNCEMENT, "message": "Web Unsafe", "starts_on": today, **link}
		self.assertRaises(frappe.ValidationError, make, unsafe)
		frappe.set_user("Guest")
		shown = [
			row["message"] for row in web.get_site()["announcements"] if row["message"].startswith("Web ")
		]
		self.assertEqual(shown, ["Web Today", "Web Open End"])

	def test_a_portal_list_shows_the_sign_of_each_amounts_currency(self):
		use_default(self, "currency", "GBP")
		_, missionary = make_missionary("web-signs")
		giver = {"doctype": "Mit Contacts Supporter", "full_name": "Websigns Giver", "missionary": missionary}
		giver = make(giver).name
		gifts = {}
		for currency in ("GBP", "USD"):
			gift = {"doctype": DONATION, "supporter": giver, "amount": 5, "currency": currency}
			gifts[currency] = frappe.get_doc({**gift, "donation_date": frappe.utils.today()}).insert().name
		rows = {row["name"]: row["amount"] for row in portal.get_records(DONATION)["rows"]}
		for currency, name in gifts.items():
			self.assertEqual(rows[name], frappe.utils.fmt_money(5, currency=currency))
		self.assertNotEqual(rows[gifts["GBP"]], rows[gifts["USD"]])

	def test_the_portal_shows_and_finds_records_by_name(self):
		user, missionary = make_missionary("web-names")
		_, other = make_missionary("web-names-other")
		supporter = {"doctype": "Mit Contacts Supporter"}
		mine = make({**supporter, "full_name": "Webnames Mine", "missionary": missionary}).name
		theirs = make({**supporter, "full_name": "Webnames Theirs", "missionary": other}).name
		gifts = []
		for giver in (mine, theirs):
			gift = {"doctype": DONATION, "missionary": missionary, "supporter": giver, "amount": 5}
			gifts.append(frappe.get_doc({**gift, "donation_date": frappe.utils.today()}).insert().name)
		church = make({"doctype": CHURCH, "church_name": "Webnames Chapel", "country": "United States"})
		visit = {"doctype": "Mit Deputation Church Visit", "missionary": missionary, "church": church.name}
		visit = make({**visit, "visit_date": frappe.utils.today()}).name

		frappe.set_user(user)
		rows = {row["name"]: row["supporter_name"] for row in portal.get_records(DONATION)["rows"]}
		self.assertEqual([rows[gift] for gift in gifts], ["Webnames Mine", "Webnames Theirs"])
		found = portal.get_records(DONATION, search="names mine")["rows"]
		self.assertEqual([row["name"] for row in found], [gifts[0]])
		talk = {"doctype": INTERACTION, "missionary": missionary, "supporter": mine}
		talks = [frappe.get_doc(talk).insert() for _number in range(2)]
		frappe.db.set_value(INTERACTION, talks[1].name, "supporter", theirs)
		rows = {row["name"]: row["supporter"] for row in portal.get_records(INTERACTION)["rows"]}
		self.assertEqual([rows[talk.name] for talk in talks], ["Webnames Mine", theirs])
		frappe.db.set_value(INTERACTION, talks[1].name, "supporter", None)
		self.assertFalse(portal.get_records(INTERACTION, search="names nobody")["rows"])
		record = portal.get_record(DONATION, gifts[0])
		fields = {f["label"]: f for section in record["sections"] for f in section["fields"]}
		self.assertEqual(fields["Supporter"]["value"], "Webnames Mine")
		self.assertNotIn("Series", fields)
		frappe.set_user("Administrator")
		found = portal.get_records("Mit Deputation Church Visit", search="names chap")["rows"]
		self.assertEqual([(row["name"], row["church_name"]) for row in found], [(visit, "Webnames Chapel")])
		self.assertEqual(portal.get_record("Mit Deputation Church Visit", visit)["title"], "Webnames Chapel")
		members = {"list_name": "Webnames", "missionary": missionary, "members": [{"supporter": mine}]}
		mailing_list = make({"doctype": MAILING_LIST, **members}).name
		record = portal.get_record(MAILING_LIST, mailing_list)
		tables = [f["rows"] for section in record["sections"] for f in section["fields"] if f.get("rows")]
		self.assertEqual(tables[0][0]["supporter"], "Webnames Mine")

	def test_an_organization_admin_and_a_trip_leader_read_names_and_no_codes(self):
		_, missionary = make_missionary("web-admin-names")
		admin = make_user("web-admin@example.com", "Organization Admin")
		organization = {"doctype": "Mit Directory Organizations", "organization_name": "Webadmin Mission"}
		organization = make({**organization, "admin_user": admin}).name
		frappe.db.set_value(MISSIONARY, missionary, "organization", organization)
		supporter = {"doctype": "Mit Contacts Supporter", "full_name": "Webadmin Giver"}
		supporter = make({**supporter, "missionary": missionary})
		promise = {"supporter": supporter.name, "amount": 5, "start_date": frappe.utils.today()}
		pledge = make({"doctype": "Mit Stewardship Pledge", **promise})
		recurring = make({"doctype": "Mit Stewardship Recurring Donation", **promise})
		gift = {"doctype": DONATION, "supporter": supporter.name, "amount": 5}
		gift = make({**gift, "donation_date": frappe.utils.today()})
		thanks = frappe.get_doc("Mit Correspondence Gift Thank You", {"donation": gift.name})
		trip = make({"doctype": "Mit Trips", "trip_name": "Webadmin Trip", "missionary": missionary}).name
		expense = {"doctype": "Mit Stewardship Expense", "trip": trip, "missionary": missionary, "amount": 5}
		make({**expense, "category": "Travel", "description": "Bus", "expense_date": frappe.utils.today()})

		for name in ("Webadmin Giver", "Webadmin Donor"):
			supporter.full_name = name
			supporter.save()
			for doc in (gift, pledge, recurring):
				with self.subTest(name=name, doctype=doc.doctype), self.set_user(admin):
					(row,) = portal.get_records(doc.doctype, search=name.lower())["rows"]
					self.assertEqual((row["name"], row["supporter_name"]), (doc.name, name))
					self.assertNotIn(supporter.name, row.values())
					sections = portal.get_record(doc.doctype, doc.name)["sections"]
					fields = {f["label"]: f["value"] for section in sections for f in section["fields"]}
					self.assertEqual(fields["Supporter"], name)
		with self.set_user(admin):
			(row,) = portal.get_records(thanks.doctype, search="webadmin")["rows"]
			self.assertNotIn(supporter.name, row.values())
		with self.set_user(make_user("web-leader@example.com", "Trip Leader")):
			rows = portal.get_records("Mit Stewardship Expense")["rows"]
		title = frappe.db.get_value(MISSIONARY, missionary, "missionary_name")
		self.assertIn(title, [row["missionary"] for row in rows])

		frappe.db.set_value(DONATION, gift.name, "supporter_name", None)
		name_supporters_on_gifts.execute()
		self.assertEqual(frappe.db.get_value(DONATION, gift.name, "supporter_name"), "Webadmin Donor")

	def test_a_portal_record_keeps_the_lines_of_a_text_and_an_address_on_one(self):
		_, missionary = make_missionary("web-lines")
		supporter = {"doctype": "Mit Contacts Supporter", "full_name": "Weblines", "missionary": missionary}
		supporter = make(supporter).name
		mailing = {"doctype": "Mit Correspondence Postal Mailing", "mailing_title": "Weblines"}
		mailing.update(missionary=missionary, mailing_date=frappe.utils.today(), notes="Fold\nStamp")
		mailing = make({**mailing, "recipients": [{"supporter": supporter}]})
		mailing.recipients[0].db_set("address_display", "1 Main St<br>Berea")
		record = portal.get_record(mailing.doctype, mailing.name)
		fields = {f["fieldname"]: f for section in record["sections"] for f in section["fields"]}
		self.assertEqual(fields["notes"]["value"], "Fold\nStamp")
		self.assertEqual(fields["recipients"]["rows"][0]["address_display"], "1 Main St, Berea")

	def test_a_member_opens_only_what_the_portal_says_they_can(self):
		church = {"doctype": CHURCH, "church_name": "Webopen Chapel", "country": "United States"}
		church = make({**church, "status": "Active", "visibility": "Public"}).name
		frappe.set_user(make_member("web-open@example.com"))
		self.assertEqual([module["name"] for module in portal.get_modules()], ["Directory"])
		row = portal.get_records(CHURCH, search="Webopen")["rows"][0]
		self.assertEqual((row["name"], row["can_open"]), (church, False))
		self.assertRaises(frappe.PermissionError, portal.get_record, CHURCH, church)
		frappe.set_user("Administrator")
		modules = {module["name"] for module in portal.get_modules()}
		self.assertEqual(modules, {sidebar["name"] for sidebar in portal._app_sidebars()})
		self.assertTrue(portal.get_records(CHURCH, search="Webopen")["rows"][0]["can_open"])

	def test_the_sender_and_the_review_notes_are_for_admins(self):
		listing = self.submit_listing("Web Private Sender", email="not an address")
		self.assertIn("not an address", listing.review_notes)
		self.assertFalse(listing.notes)
		listing.update({"status": "Active", "address_line": "1 Elm Street"}).save()
		listing.update({"review_notes": "Called the sender", "city": "Leeds"}).save(ignore_version=False)
		history = frappe.db.get_value(
			"Version", {"docname": listing.name, "data": ["like", "%Leeds%"]}, "data"
		)
		self.assertNotIn("Called the sender", history)
		missionary, _ = make_missionary("web-reader")
		readers = {
			missionary: False,
			make_user("web-church@example.com", "Missions Church User"): False,
			make_user("web-agency@example.com", "Agency User"): False,
			make_user("web-admin@example.com", "Organization Admin"): True,
		}
		private = ("submitter_name", "submitter_email", "review_notes")
		for user, is_admin in readers.items():
			frappe.set_user(user)
			record = portal.get_record(LISTING, listing.name)
			shown = {field["fieldname"] for section in record["sections"] for field in section["fields"]}
			self.assertIn("phone", shown, user)
			self.assertEqual(shown.issuperset(private), is_admin, user)
			self.assertEqual(not shown.isdisjoint(private), is_admin, user)
			row = frappe.get_list(LISTING, filters={"name": listing.name}, fields=["name", *private])[0]
			self.assertEqual(any(row.get(field) for field in private), is_admin, user)

	def test_members_see_how_to_reach_a_listing_and_visitors_do_not(self):
		listing = make(
			{
				"doctype": LISTING,
				"listing_title": "Web Reach",
				"listing_type": "Housing",
				"status": "Active",
				"phone": "555-0100",
			}
		).name
		missionary, _ = make_missionary("web-reach")
		readers = {
			missionary: True,
			make_user("web-reach-church@example.com", "Missions Church User"): True,
			make_user("web-reach-agency@example.com", "Agency User"): True,
			"Guest": False,
		}
		for user, can_see in readers.items():
			frappe.set_user(user)
			market = web.get_marketplace()
			contact = next(row["contact"] for row in market["listings"] if row["name"] == listing)
			self.assertEqual((market["can_see_contacts"], bool(contact)), (can_see, can_see), user)
