# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for missionsit.menu_groups: each reader's lists fall into In Use, Rarely Used and Never Used, the
menu stays as it ships until three lists are used, and the groups are kept for the day."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from missionsit import menu_groups
from missionsit.mit_deputation.test_deputation_log import make, make_missionary

LONG_AGO = "2020-01-01 09:00:00"


def add(doctype: str, missionary: str, long_ago: bool = False, **fields) -> str:
	"""A record of *doctype* for *missionary*, last changed today or LONG_AGO."""
	name = make({"doctype": doctype, "missionary": missionary, **fields}).name
	if long_ago:
		frappe.db.set_value(doctype, name, "modified", LONG_AGO, update_modified=False)
	return name


class TestMenuGroups(IntegrationTestCase):
	def tearDown(self):
		frappe.set_user("Administrator")

	def test_menu_stays_as_shipped_until_three_lists_are_used(self):
		user, missionary = make_missionary("menu-new")
		add("Mit Missionary Language", missionary, language_name="Greek")
		add("Mit Missionary Equipment", missionary, item_name="Projector")
		frappe.set_user(user)
		self.assertIsNone(menu_groups.get_menu_groups("Missionary", refresh=True))
		self.assertIsNone(menu_groups.get_menu_groups("Directory", refresh=True))

	def test_lists_fall_into_their_groups(self):
		user, missionary = make_missionary("menu-groups")
		add("Mit Missionary Language", missionary, language_name="Greek")
		add("Mit Missionary Equipment", missionary, item_name="Projector")
		add("Mit Missionary Training", missionary, long_ago=True, training_name="Seminary")
		# Old, but its expiry is in Waiting on you, so it stays In Use.
		add(
			"Mit Missionary Document",
			missionary,
			long_ago=True,
			document_type="Visa",
			expiry_date=add_days(today(), 10),
		)
		frappe.set_user(user)
		groups = menu_groups.get_menu_groups("Missionary", refresh=True)
		self.assertEqual(set(groups), set(menu_groups.GROUPS))
		self.assertTrue(
			{"Mit Missionary Language", "Mit Missionary Equipment", "Mit Missionary Document"}
			<= set(groups["in_use"])
		)
		self.assertEqual(groups["rarely_used"], ["Mit Missionary Training"])
		self.assertIn("Mit Missionary Vehicle", groups["never_used"])
		# Each list once, in the order the menu ships in.
		placed = [doctype for group in menu_groups.GROUPS for doctype in groups[group]]
		self.assertEqual(len(placed), len(set(placed)))
		shipped = menu_groups._get_menu_doctypes("Missionary")
		self.assertEqual(groups["never_used"], [d for d in shipped if d in groups["never_used"]])

	def test_groups_are_kept_for_the_day_until_refreshed(self):
		user, missionary = make_missionary("menu-cache")
		for doctype, field in (
			("Mit Missionary Language", "language_name"),
			("Mit Missionary Equipment", "item_name"),
			("Mit Missionary Training", "training_name"),
		):
			add(doctype, missionary, **{field: "Cache"})
		frappe.set_user(user)
		first = menu_groups.get_menu_groups("Missionary", refresh=True)
		self.assertIn("Mit Missionary Vehicle", first["never_used"])
		frappe.set_user("Administrator")
		add("Mit Missionary Vehicle", missionary, vehicle_name="Cart")
		frappe.set_user(user)
		self.assertEqual(menu_groups.get_menu_groups("Missionary"), first)
		self.assertIn(
			"Mit Missionary Vehicle", menu_groups.get_menu_groups("Missionary", refresh=True)["in_use"]
		)
