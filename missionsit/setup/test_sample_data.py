# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the sample data: it loads from start to end, and a second load adds nothing."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from missionsit.setup.sample_data import load_sample_data


def count_records() -> dict[str, int]:
	"""How many records each of the app's doctypes has."""
	doctypes = frappe.get_all("DocType", {"name": ["like", "Mit %"], "issingle": 0}, pluck="name")
	return {doctype: frappe.db.count(doctype) for doctype in doctypes}


class TestSampleData(IntegrationTestCase):
	def setUp(self):
		# The load commits at its end; keep its records out of the database.
		commit = patch.object(frappe.db, "commit")
		commit.start()
		self.addCleanup(commit.stop)
		self.addCleanup(frappe.db.rollback)

	def test_it_loads_and_a_second_load_adds_nothing(self):
		load_sample_data()
		records = count_records()
		load_sample_data()

		self.assertEqual(count_records(), records)
