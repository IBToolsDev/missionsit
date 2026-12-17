# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for how an AI agent drafts a prayer letter: the block guide, what a draft may hold, the
missionary scope, and the Letter Writer agent on a Frappe with Flow."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import get_url_to_form

from missionsit.ai.switch import SETTINGS, has_flow
from missionsit.mit_correspondence import ai as letters
from missionsit.mit_correspondence.doctype.mit_correspondence_editor import renderer
from missionsit.mit_correspondence.test_correspondence_records import make_missionary

BLOCKS = [
	{"block_type": "Text", "content": "<p>Dear {first_name},</p><script>alert(1)</script>"},
	{"block_type": "Prayer Requests", "heading": "Please pray for", "items": "Visas\nRain"},
	{"block_type": "Goal", "heading": "New van", "percent": 140, "caption": "$3,200 of $5,000"},
	{"block_type": "Sign-off", "content": "<p>With love,</p>", "heading": "Tim and Ann"},
]


class TestLetterAI(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def test_guide_names_every_allowed_block_but_html(self):
		guide = letters.get_letter_blocks()
		types = [block["block_type"] for block in guide["blocks"]]
		self.assertNotIn("HTML", types)
		self.assertEqual(set(types), set(renderer.BLOCK_TYPES) - {"HTML"})
		self.assertIn("{first_name}", guide["merge_fields"])
		for block in guide["blocks"]:
			self.assertTrue(set(block["fields"]) <= set(renderer.BLOCK_FIELDS), block["block_type"])

	def test_draft_is_saved_as_a_draft_with_clean_blocks(self):
		_user, missionary = make_missionary("ai-draft")
		result = letters.draft_prayer_letter("December news", BLOCKS, missionary=missionary)
		doc = frappe.get_doc(letters.PRAYER_LETTER, result["name"])
		self.assertEqual((doc.status, doc.publish_on_web, doc.missionary), ("Draft", 0, missionary))
		self.assertTrue(doc.letter_date)
		self.assertEqual(result["url"], get_url_to_form(doc.doctype, doc.name))
		self.assertEqual([row.block_type for row in doc.blocks], [b["block_type"] for b in BLOCKS])
		self.assertNotIn("<script", doc.blocks[0].content)
		self.assertEqual(doc.blocks[2].percent, 100)
		self.assertIn("Visas", renderer.render(doc, "email"))

	def test_draft_refuses_what_would_render_wrong(self):
		_user, missionary = make_missionary("ai-refuse")
		bad = (
			[{"block_type": "HTML", "html": "<p>hi</p>"}],
			[{"block_type": "Banner"}],
			[{"block_type": "Heading", "heading": "Hi", "colour": "red"}],
			[{"block_type": "Button", "button_label": "Give", "button_url": "javascript:alert(1)"}],
			[{"block_type": "Image", "image": "https://example.com/made-up.jpg"}],
			[],
		)
		for blocks in bad:
			with self.assertRaises(frappe.ValidationError, msg=str(blocks)):
				letters.draft_prayer_letter("Bad", blocks, missionary=missionary)

	def test_missionary_drafts_only_their_own_letter(self):
		user_a, missionary_a = make_missionary("ai-scope-a")
		_user_b, missionary_b = make_missionary("ai-scope-b")
		frappe.set_user(user_a)
		result = letters.draft_prayer_letter("Mine", BLOCKS[:1])
		self.assertEqual(
			frappe.db.get_value(letters.PRAYER_LETTER, result["name"], "missionary"), missionary_a
		)
		self.assertNotIn(missionary_b, [m.name for m in letters.get_letter_blocks()["missionaries"]])
		with self.assertRaises(frappe.PermissionError):
			letters.draft_prayer_letter("Not mine", BLOCKS[:1], missionary=missionary_b)

	def test_letter_writer_agent_and_its_tools(self):
		if not has_flow():
			self.skipTest("This Frappe has no Flow.")
		from missionsit.ai import flow

		self.assertTrue(flow.draft_prayer_letter.requires_confirmation)
		self.assertFalse(flow.letter_blocks.requires_confirmation)
		self.assertIn("blocks", flow.draft_prayer_letter.parameters["required"])
		frappe.db.set_single_value(SETTINGS, "enabled", 0)
		ctx = flow.ToolContext(session_id="test", agent="missionsit/Letter Writer", user="Administrator")
		with self.assertRaises(frappe.ValidationError):
			flow.letter_blocks(ctx=ctx)
		agents = flow.agents()
		if agents:
			self.assertEqual(agents[0].name, "missionsit/Letter Writer")
