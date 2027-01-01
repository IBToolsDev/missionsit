# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the module homes' headers: five figures, each with a line under it, and at most three
buttons, so every home reads the same way. And for how they add up money: never one currency with another."""

import importlib
from pathlib import Path

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.module_home import (
	excerpt,
	in_currency,
	left_out_text,
	main_currency,
	plain_text,
	sum_in_currency,
)

STATS = 5
MOST_BUTTONS = 3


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


class TestUndatedRecords(IntegrationTestCase):
	def test_no_home_compares_a_date_in_a_way_that_counts_a_missing_one(self):
		"""Frappe counts an empty date as before any date, so a waiting row uses mh.before or mh.on_or_before.
		A text message that is Scheduled always has its time."""
		for module in get_home_modules():
			get_attention = getattr(importlib.import_module(module), "get_attention", None)
			for row in filter(None, get_attention() if get_attention else []):
				meta = frappe.get_meta(row["doctype"])
				for fieldname, value in row["filters"].items():
					field = meta.get_field(fieldname)
					if not field or field.fieldtype not in ("Date", "Datetime") or field.mandatory_depends_on:
						continue
					with self.subTest(home=module, row=row["label"]):
						self.assertNotIn(value[0], ("<", "<="))


class TestText(IntegrationTestCase):
	def test_the_text_of_an_editor_field_keeps_its_paragraphs(self):
		story = "<div class='ql-editor'><p>God &amp; the church.</p><p><br></p><p>He gave<br>more.</p></div>"
		self.assertEqual(plain_text(story), "God & the church.\n\nHe gave\nmore.")
		self.assertEqual(plain_text("<ul><li>One</li><li>Two</li></ul>"), "One\nTwo")
		self.assertEqual(excerpt(story), "God & the church. He gave more.")
		self.assertEqual(plain_text(None), "")


class TestMoney(IntegrationTestCase):
	def setUp(self):
		use_currency(self, "EUR")

	def test_a_total_is_in_one_currency_and_counts_what_it_leaves_out(self):
		amounts = [(100, "USD"), (0.1, "USD"), (0.2, None), (30000, "JPY"), (7, "EUR"), (None, "USD")]
		self.assertEqual(sum_in_currency(amounts, "USD"), (100.3, 2))
		self.assertEqual(sum_in_currency(iter(amounts)), (7.2, 4))
		self.assertEqual(sum_in_currency([]), (0, 0))

	def test_a_home_counts_the_currency_that_most_records_are_in(self):
		records = [frappe._dict(currency=currency) for currency in ("USD", "USD", None, "KES")]
		self.assertEqual(main_currency(records), "USD")
		self.assertEqual(main_currency(records[1:]), "EUR")
		self.assertEqual(main_currency([]), "EUR")
		kept, currency, left_out = in_currency(records)
		self.assertEqual((len(kept), currency, left_out), (3, "USD", 1))

	def test_the_text_says_how_many_are_left_out(self):
		self.assertEqual(left_out_text(0), "")
		self.assertIn("1 amount ", left_out_text(1))
		self.assertIn("3 amounts ", left_out_text(3))
