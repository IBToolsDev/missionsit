# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for the upkeep of the directory: a church shows its newest verification under the name of who
recorded it, a missionary without access is shown how to ask for it, and a login keeps one Missionary
record."""

from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, now_datetime

from missionsit.mit_deputation.doctype.mit_deputation_church_map.mit_deputation_church_map import (
	get_church_map,
)
from missionsit.mit_deputation.page.deputation import deputation
from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import hide_new_church
from missionsit.mit_directory.page.directory.directory import get_attention, get_home
from missionsit.patches import copy_newest_church_verification

CHURCH = "Mit Directory Church"
VERIFICATION = "Mit Directory Church Verification"
MISSIONARY = "Mit Directory Missionaries"
ACCESS = "Mit Directory Access Request"
SUBMISSION = "Mit Directory Church Submission"


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


class TestDirectoryUpkeep(IntegrationTestCase):
	def setUp(self):
		self.church = make({"doctype": CHURCH, "church_name": "Upkeep Test Church"}).name
		self.user = make(
			{
				"doctype": "User",
				"email": "upkeep-missionary@example.com",
				"first_name": "Upkeep",
				"send_welcome_email": 0,
				"roles": [{"role": "Missionary"}],
			}
		).name
		self.missionary = make(
			{"doctype": MISSIONARY, "missionary_name": "Upkeep Missionary", "user": self.user}
		).name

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

		self.assertRaises(frappe.ValidationError, self.verify, 2, "Moved")

	def test_patch_shows_the_newest_verification(self):
		self.verify(0, "Confirmed Active")
		frappe.db.set_value(CHURCH, self.church, "last_verified", add_days(now_datetime(), -700))
		copy_newest_church_verification.execute()
		self.assertEqual(self.shown()[0], getdate())

	def test_a_verification_names_who_recorded_it(self):
		frappe.db.set_value(MISSIONARY, self.missionary, "sending_church", self.church)
		frappe.set_user(self.user)
		values = {"doctype": VERIFICATION, "church": self.church, "outcome": "Confirmed Active"}
		record = frappe.get_doc({**values, "verified_by": "Administrator"}).insert()
		self.assertEqual(record.verified_by, self.user)
		record.verified_by = "Administrator"
		record.save()
		self.assertEqual(record.verified_by, self.user)
		self.assertEqual(frappe.get_meta(VERIFICATION).get_field("verified_by").default, "__user")

	def test_a_missionary_without_access_is_shown_how_to_ask(self):
		frappe.set_user(self.user)
		home = get_home()
		self.assertNotIn("empty", home["headline"])
		self.assertEqual(
			[action.get("doctype") for action in home["actions"] if not action.get("url")],
			["Mit Directory Access Request"],
		)
		for page in (home, deputation.get_home()):
			offered = [link["doctype"] for link in page["links"] if link["can_create"]]
			self.assertNotIn(CHURCH, offered)
		bootinfo = frappe._dict(user=frappe._dict(can_create=[CHURCH, VERIFICATION]))
		hide_new_church(bootinfo)
		self.assertEqual(bootinfo.user.can_create, [VERIFICATION])

		frappe.set_user("Administrator")
		make({"doctype": "Mit Directory Access Request", "missionary": self.missionary}).db_set(
			"status", "Approved"
		)
		frappe.set_user(self.user)
		self.assertIn(CHURCH, [action.get("doctype") for action in get_home()["actions"]])
		bootinfo.user.can_create.append(CHURCH)
		hide_new_church(bootinfo)
		self.assertIn(CHURCH, bootinfo.user.can_create)

	def test_a_missionary_reads_a_request_that_an_admin_made_for_them(self):
		request = make({"doctype": ACCESS, "missionary": self.missionary}).name
		other = make({"doctype": MISSIONARY, "missionary_name": "Upkeep Other"}).name
		make({"doctype": ACCESS, "missionary": other})
		frappe.set_user(self.user)
		self.assertEqual(frappe.get_list(ACCESS, pluck="name"), [request])
		doc = frappe.get_doc(ACCESS, request)
		doc.check_permission("read")
		doc.status = "Approved"
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_only_an_admin_is_told_what_waits_for_a_review(self):
		make({"doctype": ACCESS, "missionary": self.missionary})

		def is_told() -> bool:
			return bool({ACCESS, SUBMISSION} & {row["doctype"] for row in get_attention()})

		self.assertTrue(is_told())
		frappe.set_user(self.user)
		self.assertFalse(is_told())

	def test_a_login_keeps_one_missionary_record(self):
		second = {"doctype": MISSIONARY, "missionary_name": "Upkeep Again", "user": self.user}
		self.assertRaisesRegex(frappe.ValidationError, "Upkeep Missionary", make, second)

	def test_a_place_to_stay_that_is_not_available_is_not_pinned(self):
		church = frappe.get_doc(CHURCH, self.church)
		church.update(
			{
				"status": "Active",
				"location": '{"type":"FeatureCollection","features":[{"type":"Feature","properties":{},"geometry":{"type":"Point","coordinates":[10,20]}}]}',
			}
		)
		church.append("accommodations", {"accommodation_type": "Room", "available": 0})
		church.save()

		def pinned() -> list:
			return [pin["id"] for pin in get_church_map(accommodation="Room")["layers"]["accommodation"]]

		self.assertNotIn(self.church, pinned())
		church.accommodations[0].available = 1
		church.save()
		self.assertIn(self.church, pinned())

	def test_the_home_counts_one_church_in_the_singular(self):
		with patch("missionsit.mit_directory.page.directory.directory.mh.count", return_value=1):
			self.assertIn("1 active church,", get_home()["headline"])
