# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for Presentations: the talk or handout is written in the letter editor and prints on paper only."""

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.mit_configs.doctype.mit_configs_editor import renderer
from missionsit.mit_deputation.test_deputation_log import make, make_missionary

PRESENTATION = "Mit Deputation Presentation"


class TestDeputationPresentation(IntegrationTestCase):
	def test_presentation_is_written_in_the_editor_and_prints(self):
		config = renderer.get_registry()[PRESENTATION]
		self.assertEqual(config["outputs"], ["pdf", "print"])
		_, missionary = make_missionary("presentation")
		doc = make(
			{
				"doctype": PRESENTATION,
				"presentation_name": "Test talk",
				"missionary": missionary,
				"blocks": [
					{"block_type": "Heading", "heading": "Come over and help us"},
					{"block_type": "Text", "content": "<p>A city with one small church.</p>"},
				],
			}
		)
		html = renderer.render(doc, "print")
		self.assertIn("Come over and help us", html)
		self.assertIn("one small church", html)
