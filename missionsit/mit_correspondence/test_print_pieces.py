# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the newsletter, bulletin insert and prayer card: how each prints on letter sheets, how a newsletter
is numbered, published and sent, and that each missionary reaches only their own."""

from unittest.mock import patch

import frappe
from bs4 import BeautifulSoup
from frappe.tests import IntegrationTestCase

from missionsit.mit_configs.editor import api as editor
from missionsit.mit_configs.editor import paper, renderer
from missionsit.mit_correspondence.page.correspondence.correspondence import get_home
from missionsit.mit_correspondence.test_correspondence_records import make_missionary

NEWSLETTER = "Mit Correspondence Newsletter"
INSERT = "Mit Correspondence Bulletin Insert"
CARD = "Mit Correspondence Prayer Card"
CAMPAIGN = "Mit Correspondence Email Campaign"
MAILING = "Mit Correspondence Postal Mailing"
GIVE = {"block_type": "Button", "button_label": "Give", "button_url": "https://example.org/give"}


def card(missionary: str, **values):
	return frappe.get_doc(
		{
			"doctype": CARD,
			"title": "Test Card",
			"missionary": missionary,
			"tagline": "Serving in Greece",
			"card_size": "Wallet",
			"blocks": [{"block_type": "Prayer Requests", "items": "Open doors"}, GIVE],
			**values,
		}
	)


class TestPrintPieces(IntegrationTestCase):
	def test_prayer_card_prints_fronts_then_backs_on_letter_sheets(self):
		_user, missionary = make_missionary("card")
		wallet = card(missionary)
		html = renderer.render(wallet, "pdf")
		self.assertEqual(html.count('class="mit-sheet"'), 2)  # fronts, then backs
		self.assertEqual(html.count('class="mit-cell"'), 20)  # ten cards a sheet
		self.assertIn("Serving in Greece", html)
		self.assertIn("data:image/svg+xml;base64,", html)  # the give link prints as a QR code
		options = paper.get_pdf_options(wallet, renderer.get_config(CARD))
		self.assertEqual((options["orientation"], options["margin-top"]), ("Portrait", "0mm"))

		bookmark = card(missionary, card_size="Bookmark", sides="Front only")
		html = renderer.render(bookmark, "print")
		self.assertEqual(html.count('class="mit-sheet"'), 1)
		self.assertEqual(html.count('class="mit-cell"'), 5)
		self.assertNotIn("Open doors", html)  # no back
		self.assertEqual(
			paper.get_pdf_options(bookmark, renderer.get_config(CARD))["orientation"], "Landscape"
		)

	def test_the_give_code_keeps_its_corner_beside_a_long_text(self):
		_user, missionary = make_missionary("corner")
		give_url = "https://example.org/give/corner"
		settings = frappe.get_single("Mit Configs Settings")
		settings.append("styles", {"missionary": missionary, "give_url": give_url})
		settings.save()
		long_text = {"block_type": "Text", "content": "<p>Thank you for your prayers.</p>" * 40}
		insert = frappe.get_doc(
			{"doctype": INSERT, "title": "Long", "missionary": missionary, "blocks": [long_text]}
		)
		sizes = {"Wallet": 10, "Postcard": 2, "Bookmark": 5}
		pieces = [
			(card(missionary, card_size=size, blocks=[long_text]), count) for size, count in sizes.items()
		]
		for piece, count in (*pieces, (insert, 2)):
			with self.subTest(piece.get("card_size") or piece.doctype):
				page = BeautifulSoup(renderer.render(piece, "print"), "html.parser")
				self.assertEqual(len(page.select(f'img[src="{paper.qr_data_uri(give_url)}"]')), count)
				# the text is cut in a box of its own, and the code is outside of it
				self.assertEqual(len(page.select(".mit-text")), count)
				self.assertFalse(page.select(".mit-text img"))

		without = card(missionary, blocks=[long_text], sides="Front only")
		self.assertNotIn(paper.qr_data_uri(give_url), renderer.render(without, "print"))

	def test_a_qr_code_and_the_page_keep_their_shape_when_printed(self):
		_user, missionary = make_missionary("shape")
		svg = BeautifulSoup(paper.get_qr_svg("https://example.org/letter/1", 8, 2), "html.parser").svg
		self.assertEqual(svg["viewbox"], f"0 0 {svg['width']} {svg['height']}")
		sheet = renderer.render(card(missionary), "pdf")
		# Frappe's Chrome PDF reads the page margins from this rule, and browsers skip colors without the other
		self.assertEqual(sheet.count("0mm"), 4)
		newsletter = frappe.get_doc({"doctype": NEWSLETTER, "title": "Colors", "missionary": missionary})
		for html in (sheet, renderer.render(newsletter, "print")):
			self.assertIn("print-color-adjust: exact", html)

	def test_bulletin_insert_prints_two_to_a_landscape_sheet(self):
		_user, missionary = make_missionary("insert")
		insert = frappe.get_doc(
			{"doctype": INSERT, "title": "Pray this Sunday", "missionary": missionary, "blocks": [GIVE]}
		)
		html = renderer.render(insert, "pdf")
		self.assertEqual(html.count('class="mit-cell"'), 2)
		self.assertIn("size: 11in 8.5in", html)
		self.assertIn("Pray this Sunday", html)
		self.assertIn("data:image/svg+xml;base64,", html)
		self.assertEqual(renderer.get_config(INSERT)["outputs"], ["pdf", "print"])

	def test_links_are_buttons_in_email_and_qr_codes_on_paper(self):
		_user, missionary = make_missionary("qr")
		newsletter = frappe.get_doc(
			{"doctype": NEWSLETTER, "title": "Links", "missionary": missionary, "blocks": [GIVE]}
		)
		self.assertNotIn("data:image/svg+xml", renderer.render(newsletter, "email"))
		self.assertIn('href="https://example.org/give"', renderer.render(newsletter, "email"))
		self.assertIn("data:image/svg+xml;base64,", renderer.render(newsletter, "pdf"))

	def test_newsletter_is_numbered_and_published_at_its_own_link(self):
		_user, missionary = make_missionary("issues")
		first = frappe.get_doc({"doctype": NEWSLETTER, "title": "One", "missionary": missionary}).insert()
		second = frappe.get_doc(
			{"doctype": NEWSLETTER, "title": "Two", "missionary": missionary, "publish_on_web": 1}
		).insert()
		self.assertEqual((first.issue_number, second.issue_number), (1, 2))
		self.assertIn("Issue 2", renderer.render(second, "email"))
		self.assertTrue(renderer.web_path(second).startswith("/newsletter/"))
		self.assertEqual(len(second.web_id), 12)
		self.assertIsNone(editor.get_published_letter(second.web_id))  # the profile is not published
		with patch.object(renderer, "is_profile_published", return_value=True):
			self.assertEqual(editor.get_published_letter(second.web_id).name, second.name)
			self.assertIsNone(editor.get_published_letter(second.web_id, "Mit Correspondence Prayer Letter"))
			self.assertIsNone(editor.get_published_letter(first.web_id))  # not published

	def test_email_campaign_sends_a_newsletter_of_its_own_missionary(self):
		_user, missionary = make_missionary("campaign-news")
		_other_user, other = make_missionary("campaign-other")
		issue = frappe.get_doc(
			{
				"doctype": NEWSLETTER,
				"title": "Campaign Issue",
				"missionary": missionary,
				"blocks": [{"block_type": "Text", "content": "<p>Hello {first_name}</p>"}],
			}
		).insert()
		campaign = frappe.get_doc(
			{
				"doctype": CAMPAIGN,
				"title": "Send the issue",
				"missionary": missionary,
				"newsletter": issue.name,
			}
		)
		campaign.validate()
		self.assertIn("Hello {first_name}", campaign.get_message())
		self.assertIn("first_name", campaign._merge_fields())
		campaign.missionary = other
		self.assertRaises(frappe.ValidationError, campaign.validate)

	def test_a_sent_campaign_is_not_set_back_by_a_form_opened_earlier(self):
		_user, missionary = make_missionary("campaign-sent")
		campaign = frappe.get_doc(
			{"doctype": CAMPAIGN, "title": "Sent once", "missionary": missionary, "content": "<p>Hello</p>"}
		).insert()
		form = frappe.get_doc(CAMPAIGN, campaign.name)
		reader = frappe._dict(email="reader@example.com", first_name="Reader", full_name="Reader")
		with (
			patch.object(type(campaign), "_collect_recipient_rows", return_value=[reader]),
			patch("frappe.sendmail"),
		):
			campaign.send_now()
		self.assertRaises(frappe.TimestampMismatchError, form.save)
		sent = frappe.db.get_value(CAMPAIGN, campaign.name, ["status", "recipients_count"])
		self.assertEqual(sent, ("Sent", 1))

	def test_missionary_reaches_only_their_own_pieces(self):
		user_a, missionary_a = make_missionary("pieces-a")
		_user_b, missionary_b = make_missionary("pieces-b")
		mine = card(missionary_a).insert()
		theirs = card(missionary_b).insert()
		frappe.set_user(user_a)
		try:
			names = frappe.get_list(CARD, pluck="name")
			self.assertIn(mine.name, names)
			self.assertNotIn(theirs.name, names)
			self.assertFalse(frappe.has_permission(CARD, "read", doc=theirs.name))
			self.assertRaises(frappe.PermissionError, editor.download_pdf, CARD, name=theirs.name)
			new = frappe.get_doc({"doctype": NEWSLETTER, "title": "Mine"}).insert()
			self.assertEqual(new.missionary, missionary_a)  # filled in with their own
		finally:
			frappe.set_user("Administrator")

	def test_home_lists_the_readers_own_pieces_and_mailings(self):
		user_a, missionary_a = make_missionary("home-a")
		_user_b, missionary_b = make_missionary("home-b")
		for missionary, tag in ((missionary_a, "Home A"), (missionary_b, "Home B")):
			card(missionary, title=f"{tag} card").insert()
			for doctype in (NEWSLETTER, INSERT):
				frappe.get_doc(
					{"doctype": doctype, "title": f"{tag} piece", "missionary": missionary}
				).insert()
			frappe.get_doc(
				{"doctype": MAILING, "mailing_title": f"{tag} mailing", "missionary": missionary}
			).insert()
		frappe.set_user(user_a)
		self.addCleanup(frappe.set_user, "Administrator")
		home = get_home()
		titles = {s["key"]: {row["title"] for row in s["rows"]} for s in home["sections"]}
		self.assertEqual(titles["newsletters"], {"Home A piece"})
		self.assertEqual(titles["print"], {"Home A piece", "Home A card"})
		self.assertEqual(titles["mailings"], {"Home A mailing"})
		drafts = {row["doctype"]: row["count"] for row in home["attention"] if row["doctype"] != CAMPAIGN}
		self.assertEqual((drafts[NEWSLETTER], drafts[INSERT], drafts[MAILING]), (1, 1, 1))
