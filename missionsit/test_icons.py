# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests that each icon that a menu or a home names is in Frappe's icon set: a name that is not leaves an
empty place."""

import importlib
import json
import re
from pathlib import Path

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.test_module_homes import get_home_modules


def find_icons(value) -> set[str]:
	"""Each value of an `icon` key, at any depth."""
	if isinstance(value, dict):
		own = {value["icon"]} if value.get("icon") else set()
		return own.union(*(find_icons(item) for item in value.values()))
	if isinstance(value, list):
		return set().union(*(find_icons(item) for item in value))
	return set()


class TestIcons(IntegrationTestCase):
	def test_each_icon_is_in_frappes_icon_set(self):
		sprite = Path(frappe.get_app_path("frappe", "public", "icons", "lucide", "icons.svg")).read_text()
		known = set(re.findall(r'id="icon-([^"]+)"', sprite))
		app = Path(frappe.get_app_path("missionsit"))
		used = set()
		for pattern in ("*/sidebar/*/*.json", "dock/*/*.json"):
			for path in app.glob(pattern):
				used |= find_icons(json.loads(path.read_text()))
		for module in get_home_modules():
			used |= find_icons(importlib.import_module(module).get_home())
		self.assertGreater(len(used), 50)
		self.assertEqual(sorted(used - known), [])
