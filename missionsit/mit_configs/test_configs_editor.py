# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Configs Editor: which doctypes have it, how a letter renders as email, PDF and web,
and how merge fields are filled in for each recipient."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import set_request
from frappe.website.serve import get_response

from missionsit.mit_configs.editor import api as editor
from missionsit.mit_configs.editor import renderer

LETTER = "Mit Correspondence Prayer Letter"
CAMPAIGN = "Mit Correspondence Email Campaign"


def letter(**values):
	doc = frappe.new_doc(LETTER)
	doc.update({"title": "Test Letter", "letter_date": "2026-12-15", **values})
	return doc


class TestConfigsEditor(IntegrationTestCase):
	def test_builtin_doctypes_have_the_editor(self):
		registry = renderer.get_registry()
		self.assertIn(LETTER, registry)
		self.assertIn(CAMPAIGN, registry)
		self.assertEqual(registry[CAMPAIGN]["outputs"], ["email"])
		self.assertRaises(frappe.ValidationError, renderer.get_config, "ToDo")

	def test_renders_each_output(self):
		doc = letter()
		doc.append("blocks", {"block_type": "Heading", "heading": "News <script>"})
		doc.append("blocks", {"block_type": "Prayer Requests", "items": "Visas\nRain"})
		for mode in renderer.HTML_MODES:
			html = renderer.render(doc, mode)
			self.assertIn("News &lt;script&gt;", html, mode)
			self.assertIn("Visas", html, mode)
		self.assertTrue(renderer.render(doc, "email").lstrip().startswith("<!DOCTYPE"))
		self.assertNotIn("<html", renderer.render(doc, "email", fragment=True))
		self.assertNotIn("<html", renderer.render(doc, "web"))
		self.assertIn("@page", renderer.render(doc, "print"))  # paper, like the PDF
		self.assertNotIn("@page", renderer.render(doc, "email"))

	def test_newer_blocks_render(self):
		doc = letter()
		doc.append("blocks", {"block_type": "By the Numbers", "items": "120 | Bibles given\n8 | Baptisms"})
		doc.append("blocks", {"block_type": "Schedule", "items": "Jan 12 | First Baptist"})
		doc.append("blocks", {"block_type": "Goal", "percent": 140, "caption": "Almost there"})
		doc.append("blocks", {"block_type": "Video", "button_url": "https://youtu.be/dQw4w9WgXcQ"})
		doc.append("blocks", {"block_type": "Three Photos", "image": "/a.jpg", "image_3": "/c.jpg"})
		html = renderer.render(doc, "email")
		for text in ("Bibles given", "Baptisms", "First Baptist", "100%", "hqdefault.jpg", "/c.jpg"):
			self.assertIn(text, html)

	def test_sms_is_short_plain_text(self):
		doc = letter(intro="Dear {first_name}, <b>good</b> news &amp; more.")
		doc.append("blocks", {"block_type": "Prayer Requests", "items": "Visas\nRain"})
		doc.append("blocks", {"block_type": "Text", "content": "<p>" + "Long story. " * 80 + "</p>"})
		text = renderer.render(doc, "sms", merge={"first_name": "Tom & Ann"})
		self.assertTrue(text.startswith("Test Letter") or ": Test Letter" in text.split("\n")[0])
		self.assertIn("Dear Tom & Ann, good news & more.", text)  # plain, nothing escaped
		self.assertIn("Visas; Rain", text)
		self.assertNotIn("<", text)
		self.assertLessEqual(len(text), renderer.SMS_ROOM)
		doc.intro = ""
		text = renderer.render(doc, "sms")
		self.assertIn("Long story.", text)
		self.assertTrue(text.split("\n")[1].endswith("..."))  # the paragraph is cut at a word
		self.assertLessEqual(len(text), renderer.SMS_ROOM)

	def test_html_block_is_cleaned(self):
		doc = letter()
		doc.append(
			"blocks",
			{
				"block_type": "HTML",
				"html": '<p style="color:red" onclick="x()">Hi<script>alert(1)</script></p>',
			},
		)
		for mode in renderer.HTML_MODES:
			html = renderer.render(doc, mode)
			self.assertIn("color:red", html)
			self.assertNotIn("<script", html)
			self.assertNotIn("onclick", html)

	def test_old_content_renders_until_there_are_blocks(self):
		doc = letter(content="<p>Written before the editor.</p>")
		self.assertIn("Written before the editor.", renderer.render(doc, "email"))
		doc.append("blocks", {"block_type": "Text", "content": "<p>New words.</p>"})
		html = renderer.render(doc, "email")
		self.assertIn("New words.", html)
		self.assertNotIn("Written before the editor.", html)

	def test_merge_fields(self):
		allowed = ["first_name"]
		self.assertEqual(
			renderer.apply_merge("Dear {first_name},", {"first_name": "Ann"}, allowed), "Dear Ann,"
		)
		self.assertEqual(
			renderer.apply_merge("{first_name}", {"first_name": "<b>Ann</b>"}, allowed),
			"&lt;b&gt;Ann&lt;/b&gt;",
		)
		# a name that is not allowed, or has no value, stays as written
		self.assertEqual(
			renderer.apply_merge("{email} {first_name}", {"email": "x@y"}, allowed), "{email} {first_name}"
		)

	def test_only_an_email_waits_for_the_name_of_its_reader(self):
		doc = letter(title="Dear {full_name}", intro="Dear {first_name},")
		doc.append("blocks", {"block_type": "Text", "content": "<p>Thank you, {first_name}. {other}</p>"})
		self.assertIn("Thank you, {first_name}.", renderer.render(doc, "email"))
		self.assertIn("Thank you, Ann.", renderer.render(doc, "email", merge={"first_name": "Ann"}))
		for mode in ("web", "print", "pdf"):
			html = renderer.render(doc, mode)
			self.assertIn("Dear friend", html, mode)
			self.assertIn("Thank you, friend. {other}", html, mode)
		self.assertIn("Dear friend\nDear friend,", renderer.render(doc, "sms"))

	def test_web_page_of_a_letter_greets_a_friend(self):
		from missionsit.mit_correspondence.test_correspondence_records import make_missionary
		from missionsit.www import letter as page

		_user, missionary = make_missionary("friend")
		doc = letter(title="Dear {first_name}", intro="Thank you, {first_name}.", missionary=missionary)
		doc.publish_on_web = 1
		doc.insert()
		self.addCleanup(frappe.form_dict.pop, "name", None)
		frappe.form_dict.name = doc.web_id
		with patch.object(renderer, "is_profile_published", return_value=True):
			context = page.get_context(frappe._dict())
		self.assertEqual(context.title, "Dear friend")
		self.assertEqual(context.metatags["description"], "Thank you, friend.")
		self.assertNotIn("{first_name}", context.letter_html)

	def test_a_wrong_link_from_a_letter_opens_page_not_found(self):
		self.addCleanup(setattr, frappe.local, "request", getattr(frappe.local, "request", None))
		for path, key in (("letter/no-such-letter", "name"), ("trip-feedback/no-such-link", "key")):
			self.addCleanup(frappe.form_dict.pop, key, None)
			set_request(method="GET", path=f"/{path}")
			with self.subTest(path), patch("frappe.website.serve.ErrorPage") as error_page:
				self.assertEqual(get_response(path).status_code, 404)
				error_page.assert_not_called()

	def test_unpublished_letter_has_no_web_link(self):
		doc = letter()
		doc.name = "Test Letter"
		self.assertFalse(renderer.is_published(doc))
		self.assertNotIn("/letter/", renderer.render(doc, "email"))

	def test_palette_offers_active_blocks_in_order(self):
		settings = frappe.get_single("Mit Configs Settings")
		settings.palette = []
		settings.append("palette", {"label": "Text", "block_type": "Text", "is_standard": 1, "is_active": 1})
		settings.append(
			"palette",
			{"label": "Give monthly", "block_type": "Button", "is_active": 1, "button_url": "/give"},
		)
		settings.append("palette", {"label": "Draft", "block_type": "Quote", "is_active": 0})
		settings.append("palette", {"label": "Divider", "block_type": "Divider", "is_standard": 1})
		with patch.object(renderer, "_settings", return_value=settings):
			labels = [block["label"] for block in renderer.get_palette()]
			self.assertEqual(labels[:2], ["Text", "Give monthly"])
			self.assertNotIn("Draft", labels)
			self.assertNotIn("Divider", labels)  # listed, but inactive
			self.assertIn("Heading", labels)  # not listed yet, so offered
			give = renderer.get_palette(["Button"])
			self.assertEqual([block["label"] for block in give], ["Give monthly", "Button"])
			self.assertEqual(give[0]["preset"], {"button_url": "/give"})

	def test_blocks_tab_keeps_standard_rows_and_unique_names(self):
		settings = frappe.get_single("Mit Configs Settings")
		settings.palette = []
		settings.append("palette", {"label": "Give", "block_type": "Button"})
		settings.validate_blocks()
		standard = [row.block_type for row in settings.palette if row.is_standard]
		self.assertEqual(sorted(standard), sorted(renderer.BLOCK_TYPES))
		settings.append("palette", {"label": " give ", "block_type": "Text"})
		self.assertRaises(frappe.ValidationError, settings.validate_blocks)

	def test_group_adds_its_blocks_together(self):
		settings = frappe.get_single("Mit Configs Settings")
		settings.palette = []
		settings.append("palette", {"label": "Starter", "is_group": 1, "group_key": "g1", "is_active": 1})
		settings.append(
			"palette", {"label": "Heading", "block_type": "Heading", "in_group": "g1", "heading": "News"}
		)
		settings.append("palette", {"label": "Button", "block_type": "Button", "in_group": "g1"})
		settings.append("palette", {"label": "Empty", "is_group": 1, "group_key": "g2", "is_active": 1})
		with patch.object(renderer, "_settings", return_value=settings):
			groups = [block for block in renderer.get_palette() if block.get("is_group")]
			self.assertEqual(
				[group["label"] for group in groups], ["Starter"]
			)  # an empty group is not offered
			self.assertEqual([b["block_type"] for b in groups[0]["blocks"]], ["Heading", "Button"])
			self.assertEqual(groups[0]["blocks"][0]["preset"], {"heading": "News"})
			only_headings = [b for b in renderer.get_palette(["Heading"]) if b.get("is_group")]
			self.assertEqual([b["block_type"] for b in only_headings[0]["blocks"]], ["Heading"])

	def test_group_rows_are_cleaned(self):
		settings = frappe.get_single("Mit Configs Settings")
		settings.palette = []
		settings.append("palette", {"label": "Starter", "is_group": 1, "block_type": "Text", "heading": "x"})
		settings.append(
			"palette", {"label": "Text", "block_type": "Text", "is_standard": 1, "in_group": "nowhere"}
		)
		settings.validate_blocks()
		group = settings.palette[0]
		self.assertTrue(group.group_key)
		self.assertFalse(group.block_type or group.heading)
		self.assertFalse(settings.palette[1].in_group)  # its group does not exist, so it stands alone
		# A copy inside a group is never standard and needs no name of its own.
		settings.append(
			"palette", {"label": "", "block_type": "Text", "is_standard": 1, "in_group": group.group_key}
		)
		settings.append("palette", {"label": "", "block_type": "Text", "in_group": group.group_key})
		settings.validate_blocks()
		members = [row for row in settings.palette if row.in_group]
		self.assertEqual([(row.is_standard, row.label) for row in members], [(0, "Text"), (0, "Text")])

	def test_share_gives_the_link_and_a_qr_code(self):
		from missionsit.mit_correspondence.test_correspondence_records import make_missionary

		_user, missionary = make_missionary("share")
		name = letter(title="Shared Letter", missionary=missionary, publish_on_web=1).insert().name
		share = editor.get_share(LETTER, name)
		web_id = frappe.db.get_value(LETTER, name, "web_id")
		self.assertTrue(share["url"].endswith("/letter/" + web_id))
		self.assertTrue(share["qr_svg"].startswith("<svg"))
		self.assertTrue(share["published"])
		self.assertFalse(share["live"])  # the missionary has no published profile
		frappe.set_user("Guest")
		try:
			self.assertRaises(frappe.PermissionError, editor.get_share, LETTER, name)
		finally:
			frappe.set_user("Administrator")

	def test_published_letter_gets_a_lasting_web_id(self):
		from missionsit.mit_correspondence.test_correspondence_records import make_missionary

		_user, missionary = make_missionary("webid")
		doc = letter(title="Web ID Letter", missionary=missionary).insert()
		self.assertFalse(doc.web_id)  # not published, so no public link yet
		doc.publish_on_web = 1
		doc.save()
		web_id = doc.web_id
		self.assertEqual(len(web_id), 12)
		self.assertNotIn("Web", web_id)
		# a link that readers cannot open yet stays out of what they get
		self.assertNotIn(web_id, renderer.render(doc, "email") + renderer.render(doc, "sms"))
		with patch.object(renderer, "is_profile_published", return_value=True):
			for mode in ("email", "sms"):
				self.assertIn(web_id, renderer.render(doc, mode))
		doc.publish_on_web = 0
		doc.save()
		doc.publish_on_web = 1
		doc.save()
		self.assertEqual(doc.web_id, web_id)  # the same link, so printed QR codes keep working
		self.assertFalse(frappe.copy_doc(doc, ignore_no_copy=False).web_id)  # as Duplicate does
		# The title is not a way in; the missionary has no published profile, so nothing is public yet.
		self.assertIsNone(editor.get_published_letter("Web ID Letter"))
		with patch.object(renderer, "is_profile_published", return_value=True):
			self.assertEqual(editor.get_published_letter(web_id).name, doc.name)
			self.assertIsNone(editor.get_published_letter(doc.name))

	def test_look_for_the_page_needs_read_access(self):
		look = editor.get_look(LETTER)
		self.assertTrue(look["primary"].startswith("#"))
		self.assertRaises(frappe.ValidationError, editor.get_look, "ToDo")
		frappe.set_user("Guest")
		try:
			self.assertRaises(frappe.PermissionError, editor.get_look, LETTER)
		finally:
			frappe.set_user("Administrator")

	def test_missionary_cannot_reach_another_missionarys_letter_or_style(self):
		from missionsit.mit_correspondence.test_correspondence_records import make_missionary

		user_a, missionary_a = make_missionary("scope-a")
		_user_b, missionary_b = make_missionary("scope-b")
		name_b = letter(title="Letter B", missionary=missionary_b, publish_on_web=1).insert().name
		frappe.set_user(user_a)
		try:
			self.assertTrue(editor.get_look(LETTER, missionary_a)["primary"])
			self.assertRaises(frappe.PermissionError, editor.get_look, LETTER, missionary_b)
			self.assertRaises(frappe.PermissionError, editor.get_share, LETTER, name_b)
			self.assertRaises(frappe.PermissionError, editor.download_pdf, LETTER, name=name_b)
			draft = {"title": "Not mine", "missionary": missionary_b, "__islocal": 1}
			self.assertRaises(frappe.PermissionError, editor.preview, LETTER, draft)
			self.assertIn("Mine", editor.preview(LETTER, {"title": "Mine", "missionary": missionary_a}))
		finally:
			frappe.set_user("Administrator")

	def test_links_and_images_cannot_carry_script(self):
		doc = letter(
			cover_image='/x.jpg" onerror="alert(1)',
			blocks=[
				{"block_type": "Image", "image": "javascript:alert(1)"},
				{"block_type": "Button", "button_label": "Go", "button_url": "javascript:alert(1)"},
				{"block_type": "Button", "button_label": "Give", "button_url": "https://example.org/give"},
			],
		)
		html = renderer.render(doc, "web")
		self.assertNotIn("javascript:", html)
		self.assertNotIn('" onerror="', html)
		self.assertIn("https://example.org/give", html)
		self.assertEqual(renderer._link("mailto:a@example.org"), "mailto:a@example.org")
		self.assertEqual(renderer._abs("//evil.example/x.png"), "")

	def test_pdf_uses_the_engine_print_settings_names(self):
		with (
			patch.object(editor, "resolve_pdf_generator", return_value="chrome"),
			patch.object(editor.frappe, "call", return_value=b"%PDF-chrome") as call,
			patch.object(editor, "get_pdf") as wkhtmltopdf,
		):
			self.assertEqual(editor.make_pdf("<p>Letter</p>", editor.PDF_OPTIONS), b"%PDF-chrome")
		self.assertEqual(call.call_args.kwargs["pdf_generator"], "chrome")
		wkhtmltopdf.assert_not_called()
		with (
			patch.object(editor, "resolve_pdf_generator", return_value="wkhtmltopdf"),
			patch.object(editor, "get_pdf", return_value=b"%PDF-wk") as wkhtmltopdf,
		):
			self.assertEqual(editor.make_pdf("<p>Letter</p>", editor.PDF_OPTIONS), b"%PDF-wk")
