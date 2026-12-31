# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests that a church shows its newest verification by date, whatever order they are typed, corrected or
deleted in."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, now_datetime

from missionsit.patches import copy_newest_church_verification

CHURCH = "Mit Directory Church"
VERIFICATION = "Mit Directory Church Verification"


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


class TestChurchVerification(IntegrationTestCase):
	def setUp(self):
		self.church = make({"doctype": CHURCH, "church_name": "Verification Test Church"}).name

	def tearDown(self):
		frappe.set_user("Administrator")
		frappe.db.rollback()

	def verify(self, days: int, outcome: str, **values):
		return make(
			{
				"doctype": VERIFICATION,
				"church": self.church,
				"verified_on": add_days(now_datetime(), days),
				"verified_by": "Administrator",
				"outcome": outcome,
				**values,
			}
		)

	def shown(self) -> tuple:
		values = frappe.db.get_value(CHURCH, self.church, ["last_verified", "status"])
		return (getdate(values[0]) if values[0] else None, values[1])

	def test_a_church_shows_its_newest_verification(self):
		today, earlier = getdate(), getdate(add_days(getdate(), -700))
		newest = self.verify(0, "Confirmed Active")
		old = self.verify(-700, "Closed")
		self.assertEqual(self.shown(), (today, "Active"))

		newest.outcome = "Closed"
		newest.save()
		self.assertEqual(self.shown(), (today, "Closed"))

		# The status set by hand stays when an old verification is saved unchanged, added or deleted.
		frappe.db.set_value(CHURCH, self.church, "status", "Unknown")
		frappe.get_doc(VERIFICATION, old.name).save()
		self.verify(-300, "Moved").delete()
		self.assertEqual(self.shown(), (today, "Unknown"))

		newest.delete()
		self.assertEqual(self.shown(), (earlier, "Closed"))
		old.delete()
		self.assertEqual(self.shown(), (None, "Closed"))

	def test_patch_shows_the_newest_verification(self):
		self.verify(0, "Confirmed Active")
		frappe.db.set_value(CHURCH, self.church, "last_verified", add_days(now_datetime(), -700))
		copy_newest_church_verification.execute()
		self.assertEqual(self.shown()[0], getdate())
