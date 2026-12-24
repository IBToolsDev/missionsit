# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the module homes' headers: five figures, each with a line under it, and at most three
buttons, so every home reads the same way; that a home and the Overview say nothing about a list that their
reader cannot open; and that they never add one currency to another."""

import importlib
from pathlib import Path
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from missionsit import module_home
from missionsit.mit_configs.page.configs import configs
from missionsit.mit_deputation.test_deputation_log import make_missionary
from missionsit.mit_directory.page.directory import directory
from missionsit.mit_furlough.page.furlough import furlough as furlough_home
from missionsit.mit_missionary.page.missionary import missionary as missionary_home
from missionsit.mit_overview.page.overview import overview
from missionsit.mit_stewardship.page.stewardship import stewardship
from missionsit.mit_tentmaker.page.tentmaker import tentmaker as tentmaker_home
from missionsit.module_home import amounts_text, left_out_text, money_stat, sum_in_currency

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
		frappe.db.set_value("Mit Stewardship Financial Period", {"is_closed": 0}, "is_closed", 1)
		gifts = {"trend", "recent", "funds", "renewals", "pledged", "budget"}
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
			self.assertEqual(
				"Donation pages" in {figure["label"] for figure in dashboard["web_app"]}, gifts, role
			)
			self.assertEqual(frappe.get_message_log(), [], role)

	def test_the_overview_offers_an_account_only_what_it_can_use(self):
		with self.set_user(make_user("Agency User")):
			shortcuts = [tile["sidebar"] for tile in overview.get_shortcuts()]
			waiting = overview.get_attention()
			headline = directory.get_home()["headline"]
		self.assertIn("given to your account", headline)
		self.assertEqual(shortcuts, ["Directory", "Marketplace"])
		labels = [row["label"] for row in waiting]
		for review in ("Posts from the web app to review", "Flags to check", "Marketplace posts to review"):
			self.assertNotIn(review, labels)
		# Of the listings, only the account's own count.
		listings = [row for row in waiting if row["doctype"] == "Mit Marketplace Listing"]
		self.assertTrue(listings)
		self.assertEqual([row["filters"].get("owner") is None for row in listings], [False] * len(listings))

	def test_a_module_whose_menu_is_hidden_is_not_offered(self):
		sidebar = frappe.get_doc("Sidebar", "Marketplace")
		with patch("frappe.get_cached_doc", return_value=sidebar):
			self.assertTrue(overview.has_open_list("Marketplace"))
			for item in sidebar.items:
				item.hidden = 1
			self.assertFalse(overview.has_open_list("Marketplace"))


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

	def test_a_money_figure_adds_one_currency_and_writes_out_several(self):
		one = money_stat("Money", [(60, None), (40, "EUR"), (None, "KES")], None)
		self.assertEqual((one["value"], one["money"], one["currency"]), (100, True, "EUR"))
		mixed = money_stat("Money", [(100, "USD"), (10000, "KES")], None)
		self.assertEqual(mixed["value"], amounts_text([(100, "USD"), (10000, "KES")]))
		self.assertNotIn("money", mixed)

	def test_homes_never_add_one_currency_to_another(self):
		_, missionary = make_missionary("currency-homes")
		furlough = frappe.get_doc(
			{"doctype": "Mit Furlough", "missionary": missionary, "start_date": frappe.utils.today()}
		).insert()
		for item, cost, currency in (("Filter", 100, "USD"), ("Shoes", 10000, "KES")):
			frappe.get_doc(
				{
					"doctype": "Mit Furlough Field Supply",
					"furlough": furlough.name,
					"item_name": item,
					"cost": cost,
					"currency": currency,
				}
			).insert()
		supplies = furlough_home._supplies([furlough])
		for amount, currency in ((100, "USD"), (10000, "KES")):
			self.assertIn(frappe.utils.fmt_money(amount, currency=currency), supplies["note"])

		tentmaker = frappe.get_doc(
			{"doctype": "Mit Directory Tentmakers", "tentmaker_name": "Currency Tentmaker"}
		).insert()
		frappe.db.delete("Mit Tentmaker Income")
		for amount, currency in ((100, "USD"), (30, "EUR"), (20, None), (10000, "KES")):
			income = frappe.get_doc(
				{
					"doctype": "Mit Tentmaker Income",
					"tentmaker": tentmaker.name,
					"description": "Work",
					"amount": amount,
					"income_date": frappe.utils.today(),
				}
			).insert()
			income.db_set("currency", currency)
		chart = tentmaker_home._income()
		self.assertEqual((chart["currency"], chart["values"][-1]), ("EUR", 50))
		self.assertIn("2 amounts ", chart["total_label"])

	def test_pledged_support_keeps_each_currency_apart(self):
		user, missionary = make_missionary("currency-pledged")
		frappe.db.set_value(
			"Mit Directory Missionaries", missionary, {"currency": "USD", "full_support_target": 1000}
		)

		def pledged() -> tuple[dict, dict]:
			home = missionary_home.get_home()
			stat = next(s for s in home["stats"] if s["label"] == "Committed a month")
			return stat, next(s for s in home["sections"] if s["key"] == "support")["rows"][0]

		with self.set_user(user):
			supporter = frappe.get_doc({"doctype": "Mit Contacts Supporter", "full_name": "Pledged"}).insert()
			pledge = {
				"doctype": "Mit Stewardship Pledge",
				"supporter": supporter.name,
				"status": "Giving",
				"frequency": "Quarterly",
				"start_date": frappe.utils.today(),
			}
			frappe.get_doc({**pledge, "amount": 300, "currency": "KES"}).insert()
			stat, support = pledged()
			self.assertEqual((stat["value"], stat["currency"]), (100, "KES"))
			self.assertEqual((support["value"], support["currency"]), (0, "USD"))
			self.assertIn(left_out_text(1), support["meta"])

			frappe.get_doc({**pledge, "amount": 60, "currency": "USD"}).insert()
			stat, support = pledged()
			self.assertEqual(stat["value"], amounts_text([(100, "KES"), (20, "USD")]))
			self.assertEqual((support["value"], support["target"]), (20, 1000))
