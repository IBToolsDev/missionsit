# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Tests for Logs (Mit Deputation Log): a contact log moves its meeting request along, a travel log works
out its mileage and names itself, a log keeps only its own type's fields, and each missionary sees only
their own logs."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, getdate, today

LOG = "Mit Deputation Log"


def make(doc: dict):
	return frappe.get_doc(doc).insert(ignore_permissions=True)


def make_missionary(key: str) -> tuple[str, str]:
	user = make(
		{
			"doctype": "User",
			"email": f"deputation-log-{key}@example.com",
			"first_name": f"Log {key}",
			"send_welcome_email": 0,
			"roles": [{"role": "Missionary"}],
		}
	).name
	return user, make(
		{"doctype": "Mit Directory Missionaries", "missionary_name": f"Log {key}", "user": user}
	).name


class TestDeputationLog(IntegrationTestCase):
	def test_contact_log_moves_its_meeting_request_along(self):
		_, missionary = make_missionary("contact")
		church = make({"doctype": "Mit Directory Church", "church_name": "Log Test Church"}).name
		request = make(
			{"doctype": "Mit Deputation Meeting Request", "church": church, "missionary": missionary}
		)
		request.db_set("last_contacted", add_days(today(), -10))
		log = make(
			{
				"doctype": LOG,
				"log_type": "Contact",
				"missionary": missionary,
				"summary": "Called the pastor",
				"log_date": add_days(today(), -1),
				"meeting_request": request.name,
			}
		)
		self.assertEqual(log.church, church)
		self.assertEqual(
			getdate(frappe.db.get_value(request.doctype, request.name, "last_contacted")),
			getdate(add_days(today(), -1)),
		)
		with self.assertRaises(frappe.MandatoryError):
			make({"doctype": LOG, "log_type": "Contact", "missionary": missionary, "church": church})

	def test_travel_log_works_out_mileage_names_itself_and_keeps_only_travel_fields(self):
		_, missionary = make_missionary("travel")
		log = make(
			{
				"doctype": LOG,
				"log_type": "Travel",
				"missionary": missionary,
				"expense_type": "Mileage",
				"from_place": "Dayton",
				"to_place": "Akron",
				"miles": 200,
				"mileage_rate": 0.7,
				"contact_name": "Not for travel",
			}
		)
		self.assertEqual(log.amount, 140)
		self.assertEqual(log.summary, "Mileage: Dayton to Akron")
		self.assertFalse(log.contact_name)

	def test_each_missionary_sees_only_their_own_logs(self):
		user, missionary = make_missionary("mine")
		_, other = make_missionary("theirs")
		mine = make({"doctype": LOG, "log_type": "Travel", "missionary": missionary, "expense_type": "Meals"})
		theirs = make({"doctype": LOG, "log_type": "Travel", "missionary": other, "expense_type": "Meals"})
		frappe.set_user(user)
		try:
			seen = frappe.get_list(LOG, pluck="name")
			self.assertIn(mine.name, seen)
			self.assertNotIn(theirs.name, seen)
			self.assertFalse(frappe.has_permission(LOG, "read", doc=theirs.name))
		finally:
			frappe.set_user("Administrator")
