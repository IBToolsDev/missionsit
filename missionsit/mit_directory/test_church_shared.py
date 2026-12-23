# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for what missionaries share on a church: each update and note names who really added it, and the
original listing (Info & Sources) never changes."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

CHURCH = "Mit Directory Church"


class TestChurchShared(IntegrationTestCase):
	def test_updates_and_notes_name_who_added_them_and_the_listing_stays(self):
		church = frappe.get_doc({"doctype": CHURCH, "church_name": "Shared Test Church"}).insert()
		frappe.db.set_value(CHURCH, church.name, "info_sources", "Phone: 555-0100")
		church.reload()
		church.info_sources = "Phone: changed"
		church.append(
			"info_changes",
			{
				"updated_info": "Phone: 555-0199",
				"added_by": "Guest",
				"added_on": add_days(today(), -400),
			},
		)
		church.append("public_notes", {"note": "Ask for the pastor", "added_by": "Guest"})
		church.save()
		church.reload()
		self.assertEqual(church.info_sources, "Phone: 555-0100")
		for row, date_field in ((church.info_changes[0], "added_on"), (church.public_notes[0], "note_date")):
			self.assertEqual(row.added_by, frappe.session.user)
			self.assertEqual(getdate(row.get(date_field)), getdate(today()))

	def test_the_profile_gets_the_name_of_everybody_on_it(self):
		verifier = frappe.get_doc(
			{
				"doctype": "User",
				"email": "shared-verifier@example.com",
				"first_name": "Verity",
				"send_welcome_email": 0,
			}
		).insert()
		church = frappe.get_doc({"doctype": CHURCH, "church_name": "Named Test Church"}).insert()
		church.db_set("verified_by", verifier.name)
		church.reload()
		church.run_method("onload")
		self.assertEqual(church.get_onload("user_names")[verifier.name], "Verity")
