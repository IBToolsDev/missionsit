# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests that no page of the app loads a script or a style from another site: a page must work behind a
filter, and code from elsewhere would run with the rights of the signed-in person. Map tiles are images."""

import re
from pathlib import Path

import frappe
from frappe.tests import IntegrationTestCase

# An import or a script or style address that starts with another host, and the hosts that serve packages.
OUTSIDE = re.compile(
	r"""(?:from|import)\s*\(?\s*["'`](?:https?:)?//"""
	r"""|<script[^>]*\ssrc=["'](?:https?:)?//"""
	r"""|<link[^>]*stylesheet[^>]*href=["'](?:https?:)?//"""
	r"""|\b(?:esm\.sh|unpkg\.com|cdn\.jsdelivr\.net|cdnjs\.cloudflare\.com)\b"""
)
# In a style sheet every import and url() is loaded, fonts included.
OUTSIDE_STYLE = re.compile(r"""(?:@import|url\()\s*(?:url\()?\s*["']?(?:https?:)?//""")
# The web app is built from frontend/ and checked there; public/frontend is its build output.
SKIPPED = ("frontend", "node_modules")


class TestOutsideScripts(IntegrationTestCase):
	def test_no_page_loads_a_script_or_a_style_from_another_site(self):
		app = Path(frappe.get_app_path("missionsit"))
		found = [
			str(path.relative_to(app))
			for pattern, outside in (
				("**/*.js", OUTSIDE),
				("**/*.html", OUTSIDE),
				("**/*.css", OUTSIDE_STYLE),
			)
			for path in app.glob(pattern)
			if not set(SKIPPED) & set(path.relative_to(app).parts)
			and outside.search(path.read_text(errors="replace"))
		]
		self.assertEqual(found, [])
