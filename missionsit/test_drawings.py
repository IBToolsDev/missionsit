# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the small drawings in public/drawings, which the web app and the trip pages show."""

import re
from pathlib import Path

import frappe
from frappe.tests import UnitTestCase

APP = Path(frappe.get_app_path("missionsit"))
DRAWINGS = sorted((APP / "public" / "drawings").glob("*.svg"))
# The color of the lines, the page's accent, or the paper behind the drawing.
PAGE_COLOR = re.compile(r"none|currentColor|var\(--(?:accent|surface-base), #[0-9a-f]{3,6}\)")


class TestDrawings(UnitTestCase):
	def test_a_drawing_takes_its_colors_from_the_page(self):
		"""So the same drawing can be gold where someone gives and green for an answered prayer."""
		for drawing in DRAWINGS:
			colors = re.findall(r"(?:fill|stroke)=\"([^\"]*)\"", drawing.read_text())
			with self.subTest(drawing.name):
				self.assertEqual([color for color in colors if not PAGE_COLOR.fullmatch(color)], [])

	def test_a_screen_reader_skips_a_drawing(self):
		self.assertEqual([d.name for d in DRAWINGS if 'aria-hidden="true"' not in d.read_text()], [])

	def test_a_drawing_stays_small_without_its_styles(self):
		"""A visitor's browser can keep an older stylesheet, and an SVG without a width fills the page."""
		self.assertEqual(
			[d.name for d in DRAWINGS if not re.match(r"<svg[^>]* width=\"\d+\"", d.read_text())], []
		)

	def test_pages_show_the_drawings_that_exist(self):
		"""A missing one breaks a page in www/ and leaves a gap in the web app, on a page few people open."""
		pages = [*APP.glob("www/*.html"), APP / "frontend/index.html", *APP.glob("frontend/src/**/*.vue")]
		shown = set()
		for page in pages:
			shown.update(
				re.findall(r"(?:public/drawings/|<Drawing name=\")([\w-]+)(?:\.svg|\")", page.read_text())
			)
		self.assertEqual(sorted(shown), [drawing.stem for drawing in DRAWINGS])
