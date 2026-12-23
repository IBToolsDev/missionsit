# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the module homes' headers: five figures, each with a line under it, and at most three
buttons, so every home reads the same way; that a home and the Overview say nothing about a list that their
reader cannot open; and that they never add one currency to another."""

import importlib
from pathlib import Path

import frappe
from frappe.tests import IntegrationTestCase

from missionsit import module_home
from missionsit.mit_configs.page.configs import configs
from missionsit.mit_overview.page.overview import overview
from missionsit.mit_stewardship.page.stewardship import stewardship
from missionsit.module_home import amounts_text, left_out_text, sum_in_currency

STATS = 5
MOST_BUTTONS = 3
GOAL = "Mit Deputation Support Goal"
DESK_ROLES = (
	"Missionary",
	"Organization Admin",
	"Trip Leader",
	"Tentmaker",
	"Member Care",
	"Missions Church User",
	"Agency User",
)


def make_user(role: str) -> str:
	email = f"home-{frappe.scrub(role)}@example.com"
	if frappe.db.exists("User", email):
		return email
	user = {
		"doctype": "User",
		"email": email,
		"first_name": role,
		"send_welcome_email": 0,
		"roles": [{"role": role}],
	}
	return frappe.get_doc(user).insert(ignore_permissions=True).name


def use_currency(test, currency: str) -> None:
	"""Make *currency* the site's own for one test."""
	test.addCleanup(frappe.db.set_default, "currency", frappe.db.get_default("currency"))
	frappe.db.set_default("currency", currency)


def get_home_modules() -> list[str]:
	"""The module path of each desk page that builds a module home."""
	app = Path(frappe.get_app_path("missionsit"))
	return sorted(
		".".join(("missionsit", *path.relative_to(app).with_suffix("").parts))
		for path in app.glob("mit_*/page/*/*.py")
		if path.stem == path.parent.name and "mh.home(" in path.read_text()
	)


class TestModuleHomes(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		# The Deputation home shows how far the support has come only when there is one goal.
		frappe.db.set_value(GOAL, {"status": ["!=", "Archived"]}, "status", "Archived")
		missionary = frappe.get_doc(
			{"doctype": "Mit Directory Missionaries", "missionary_name": "Home Test Missionary"}
		).insert(ignore_permissions=True)
		frappe.get_doc(
			{
				"doctype": GOAL,
				"goal_name": "Home Test Goal",
				"missionary": missionary.name,
				"monthly_goal": 3000,
			}
		).insert(ignore_permissions=True)

	def test_each_home_has_five_figures_with_a_line_and_at_most_three_buttons(self):
		modules = get_home_modules()
		self.assertGreater(len(modules), 10)
		for module in modules:
			with self.subTest(home=module):
				home = importlib.import_module(module).get_home()
				stats = home.get("stats") or []
				self.assertEqual(len(stats), STATS, [s["label"] for s in stats])
				self.assertLessEqual(len(home.get("actions") or []), MOST_BUTTONS)
				for stat in stats:
					self.assertIn("hint", stat, stat["label"])

	def test_a_home_gives_no_figure_about_a_list_that_its_reader_cannot_open(self):
		for role in DESK_ROLES:
			with self.set_user(make_user(role)):
				for module in get_home_modules():
					home = importlib.import_module(module).get_home()
					closed = [
						stat["label"]
						for stat in home["stats"]
						if stat["doctype"] and not frappe.has_permission(stat["doctype"], "read")
					]
					self.assertEqual(closed, [], f"{role} on {module}")

	def test_a_home_names_no_record_type_that_its_reader_cannot_open(self):
		for role in DESK_ROLES:
			with self.set_user(make_user(role)):
				for module in get_home_modules():
					home = importlib.import_module(module).get_home()
					closed = [
						row["label"]
						for row in home["attention"]
						+ [row for section in home["sections"] for row in section.get("rows", [])]
						if row.get("doctype") and not frappe.has_permission(row["doctype"], "read")
					]
					self.assertEqual(closed, [], f"{role} on {module}")

	def test_a_home_does_not_say_that_a_closed_list_is_empty(self):
		gifts = {"trend", "recent", "funds", "renewals"}
		with self.set_user(make_user("Trip Leader")):
			home = stewardship.get_home()
		self.assertEqual(home["headline"], "")
		self.assertEqual(gifts & {section["key"] for section in home["sections"]}, set())
		full = stewardship.get_home()
		self.assertTrue(full["headline"])
		self.assertEqual(gifts - {section["key"] for section in full["sections"]}, set())

	def test_a_home_has_no_figure_or_block_about_a_list_that_is_closed_to_its_reader(self):
		about = {
			"directory": {"On the road"},
			"furlough": {"now", "visits"},
			"outreach": {"trend"},
			"prayer_wall": {"Intercessors"},
			"trips": {"team"},
		}
		pages = {module.rsplit(".", 1)[1]: importlib.import_module(module) for module in get_home_modules()}
		for role, shown in (("Member Care", False), ("Missionary", True)):
			with self.set_user(make_user(role)):
				for page, names in about.items():
					home = pages[page].get_home()
					found = {stat["label"] for stat in home["stats"]}
					found |= {section["key"] for section in home["sections"]}
					with self.subTest(role=role, page=page):
						self.assertEqual(names & found, names if shown else set())

	def test_only_a_system_manager_gets_the_setup_checklist(self):
		self.assertIn("setup", {section["key"] for section in configs.get_home()["sections"]})
		with self.set_user(make_user("Missions Church User")):
			home = configs.get_home()
		self.assertNotIn("setup", {section["key"] for section in home["sections"]})
		self.assertEqual(home["headline"], "")

	def test_an_empty_block_is_left_out_when_one_of_its_lists_is_closed(self):
		lists = ("Mit Trips", "Mit Stewardship Pledge")
		with self.set_user(make_user("Trip Leader")):
			self.assertIsNone(module_home.section("list", "key", "Title", reads=lists, rows=[]))
			self.assertTrue(module_home.section("list", "key", "Title", reads=lists, rows=[{"title": "A"}]))
			self.assertTrue(module_home.section("list", "key", "Title", reads=lists[0], rows=[]))

	def test_the_overview_shows_every_role_only_the_lists_it_may_open(self):
		for role in DESK_ROLES:
			with self.set_user(make_user(role)):
				# A new church account is told about on the insert, which is not a message of the page.
				frappe.clear_messages()
				dashboard = overview.get_dashboard()
				gifts = bool(frappe.has_permission("Mit Stewardship Donation", "read"))
				prayers = bool(frappe.has_permission("Mit Prayer Request", "read"))
				closed = [
					card["label"]
					for card in dashboard["cards"]
					if not frappe.has_permission(card["document_type"], "read")
				]
			self.assertEqual(closed, [], role)
			self.assertEqual("Donations" in {card["name"] for card in dashboard["cards"]}, gifts, role)
			self.assertEqual("donations" in {trend["key"] for trend in dashboard["trends"]}, gifts, role)
			self.assertEqual(dashboard["prayers"] is not None, prayers, role)
			self.assertEqual(dashboard["web_app"]["donation_pages"] is not None, gifts, role)
			self.assertEqual(frappe.get_message_log(), [], role)


class TestMoney(IntegrationTestCase):
	def setUp(self):
		use_currency(self, "EUR")

	def test_a_total_is_in_one_currency_and_counts_what_it_leaves_out(self):
		amounts = [(100, "USD"), (0.1, "USD"), (0.2, None), (30000, "JPY"), (7, "EUR"), (None, "USD")]
		self.assertEqual(sum_in_currency(amounts, "USD"), (100.3, 2))
		self.assertEqual(sum_in_currency(iter(amounts)), (7.2, 4))
		self.assertEqual(sum_in_currency([]), (0, 0))

	def test_the_text_says_how_many_are_left_out(self):
		self.assertEqual(left_out_text(0), "")
		self.assertIn("1 amount ", left_out_text(1))
		self.assertIn("3 amounts ", left_out_text(3))

	def test_amounts_in_words_keep_each_currency_apart(self):
		text = amounts_text([(10000, "KES"), (60, None), (40, "EUR"), (5, "USD"), (-5, "USD")])
		euros, shillings = (
			frappe.utils.fmt_money(amount, currency=currency)
			for amount, currency in ((100, "EUR"), (10000, "KES"))
		)
		self.assertEqual(text, f"{euros} and {shillings}")
		self.assertEqual(amounts_text([]), "")
