# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the blocks of figures that another app adds to the Outreach home through the
`ibt_outreach_totals` hook."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from missionsit import module_home as mh
from missionsit.mit_outreach.page.outreach import outreach

HOOK = "ibt_outreach_totals"
CALLS = []


def report_totals(user: str, from_date: str, to_date: str) -> list[dict]:
	CALLS.append((user, from_date, to_date))
	return [{"label": "Conversations", "value": 12}, {"label": "Gospel shared", "value": 5}]


def report_nothing(user: str, from_date: str, to_date: str) -> list[dict]:
	return []


def report_failure(user: str, from_date: str, to_date: str) -> list[dict]:
	frappe.throw("The totals are not ready.")


def hooked(*functions: str) -> dict:
	return {HOOK: [f"{__name__}.{function}" for function in functions]}


class TestOutreachTotals(IntegrationTestCase):
	def setUp(self):
		CALLS.clear()

	def get_totals_blocks(self) -> list[dict]:
		home = outreach.get_home()
		self.assertEqual(len(home["stats"]), 5)
		return [section for section in home["sections"] if section["kind"] == "stats"]

	def test_no_block_without_a_hook_or_without_figures(self):
		with self.patch_hooks({HOOK: []}):
			self.assertEqual(self.get_totals_blocks(), [])
		with self.patch_hooks(hooked("report_nothing")):
			self.assertEqual(self.get_totals_blocks(), [])

	def test_one_block_of_the_readers_own_totals_for_the_page_period(self):
		with self.patch_hooks(hooked("report_totals")):
			[block] = self.get_totals_blocks()

		self.assertEqual(
			[(row["label"], row["value"]) for row in block["rows"]],
			[("Conversations", 12), ("Gospel shared", 5)],
		)
		self.assertEqual(block["title"], frappe.get_hooks("app_title", app_name="missionsit")[0])
		self.assertEqual(CALLS, [(frappe.session.user, str(mh.month_keys()[0]), str(mh.today()))])

	def test_a_hook_that_fails_is_logged_and_left_out(self):
		messages = list(frappe.local.message_log)
		with (
			self.patch_hooks(hooked("report_failure", "report_totals")),
			patch("frappe.log_error") as log_error,
		):
			blocks = self.get_totals_blocks()

		self.assertEqual([len(block["rows"]) for block in blocks], [2])
		log_error.assert_called_once()
		self.assertIn("report_failure", log_error.call_args.kwargs["title"])
		# The hook's message would open an error dialog on the page.
		self.assertEqual(frappe.local.message_log, messages)
