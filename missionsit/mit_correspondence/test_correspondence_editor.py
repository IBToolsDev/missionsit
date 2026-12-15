# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the Correspondence Editor: which doctypes have it, how a letter renders as email, PDF and web,
and how merge fields are filled in for each recipient."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.mit_correspondence.doctype.mit_correspondence_editor import renderer

LETTER = "Mit Correspondence Prayer Letter"
CAMPAIGN = "Mit Correspondence Email Campaign"


def letter(**values):
	doc = frappe.new_doc(LETTER)
	doc.update({"title": "Test Letter", "letter_date": "2026-12-15", **values})
	return doc


class TestCorrespondenceEditor(IntegrationTestCase):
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
		for mode in renderer.MODES:
			html = renderer.render(doc, mode)
			self.assertIn("News &lt;script&gt;", html, mode)
			self.assertIn("Visas", html, mode)
		self.assertTrue(renderer.render(doc, "email").lstrip().startswith("<!DOCTYPE"))
		self.assertNotIn("<html", renderer.render(doc, "email", fragment=True))
		self.assertNotIn("<html", renderer.render(doc, "web"))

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

	def test_unpublished_letter_has_no_web_link(self):
		doc = letter()
		doc.name = "Test Letter"
		self.assertFalse(renderer.is_published(doc))
		self.assertNotIn("/letter/", renderer.render(doc, "email"))
