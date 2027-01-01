# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests that a duplicate starts afresh: it says nothing was sent, answered or thanked yet, so a copy of a
scheduled campaign does not go out, and a copy of a trip does not keep the old team."""

import frappe
from frappe.tests import IntegrationTestCase

# For each doctype, the fields that say what became of the record, with a value a copy must not keep.
KEPT_BACK = {
	"Mit Correspondence Email Campaign": {"status": "Scheduled", "recipients_count": 12},
	"Mit Correspondence Prayer Letter": {"status": "Sent", "publish_on_web": 1},
	"Mit Correspondence Newsletter": {"status": "Sent", "publish_on_web": 1},
	"Mit Correspondence Text Message": {"status": "Scheduled"},
	"Mit Correspondence Greeting Card": {"status": "Sent", "sent_on": "2026-12-01"},
	"Mit Correspondence Ministry Task": {"status": "Completed"},
	"Mit Trips Update": {"status": "Sent", "publish_on_web": 1},
	"Mit Trips Report": {"status": "Final"},
	"Mit Missionary Field Report": {"status": "Sent"},
	"Mit Prayer Alert": {"status": "Resolved", "sent_count": 4},
	"Mit Prayer Request": {"status": "Answered", "date_answered": "2026-12-01", "wall_status": "Shown"},
	"Mit Contacts Gift in Kind": {"is_thanked": 1},
	"Mit Marketplace Listing": {"review_count": 3},
}


class TestCopies(IntegrationTestCase):
	def tearDown(self):
		frappe.db.rollback()

	def test_a_copy_starts_with_the_status_of_a_new_record(self):
		for doctype, values in KEPT_BACK.items():
			old = frappe.new_doc(doctype)
			old.update(values)
			copy = frappe.copy_doc(old, ignore_no_copy=False)  # as Duplicate does
			copy._set_defaults()
			new = frappe.new_doc(doctype)
			for field in values:
				self.assertEqual(copy.get(field) or None, new.get(field) or None, (doctype, field))

	def test_a_copy_of_a_trip_has_none_of_the_old_team(self):
		trip = frappe.get_doc({"doctype": "Mit Trips", "trip_name": "Copied Trip", "status": "Full"})
		trip.append("gear", {"item": "Guitar"})
		trip.insert()
		person = frappe.get_doc(
			{"doctype": "Mit Trips Participant", "trip": trip.name, "full_name": "Carla Carrier"}
		).insert()
		trip.gear[0].update({"assigned_to": person.name, "packed": 1})
		trip.append("duties", {"participant": person.name, "duty": "Cooking"})
		trip.flags.ignore_mandatory = True
		trip.save()

		copy = frappe.copy_doc(trip, ignore_no_copy=False)
		copy.trip_name = "Next Copied Trip"
		copy.insert()
		self.assertEqual((copy.status, copy.duties), ("Planning", []))
		self.assertEqual([(g.item, g.assigned_to, g.packed) for g in copy.gear], [("Guitar", None, 0)])
