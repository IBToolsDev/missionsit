# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Recurring Donation: a scheduled gift that repeats on a frequency."""

import frappe
from frappe.model.document import Document
from frappe.utils import add_months, flt, get_last_day, getdate, today

from missionsit.mit_configs.settings import ModuleSettings

SETTINGS = ModuleSettings("Mit Configs Stewardship Settings")


FREQUENCY_TO_MONTHS = {"Monthly": 1, "Quarterly": 3, "Annual": 12}


class MitStewardshipRecurringDonation(Document):
	"""A scheduled gift that repeats on a frequency."""

	def validate(self):
		if flt(self.amount) <= 0:
			frappe.throw(frappe._("Recurring donation amount must be greater than zero."))
		self._sync_missionary_from_supporter()
		if not self.next_payment_date:
			self.next_payment_date = self.start_date

	def _sync_missionary_from_supporter(self):
		"""Set missionary from the supporter record when not already set."""
		if not self.missionary and self.supporter:
			self.missionary = frappe.db.get_value("Mit Contacts Supporter", self.supporter, "missionary")

	def advance_next_payment(self):
		"""Advance *next_payment_date* by one period. After a short month the gift goes back to the day that
		it started on. The rest of the record is not checked, so one that is no longer valid does not stop the
		daily job."""
		if self.status != "Active":
			return
		months = FREQUENCY_TO_MONTHS.get(self.frequency, 1)
		base = getdate(self.next_payment_date or today())
		following = getdate(add_months(base, months))
		start_day = getdate(self.start_date).day
		if base == get_last_day(base) and start_day > base.day:
			following = following.replace(day=min(start_day, get_last_day(following).day))
		self.db_set("next_payment_date", following)


def advance_due_recurring_donations():
	"""Scheduled daily job: nudge Recurring Donations whose next_payment_date has passed, unless the
	Stewardship settings turn it off."""
	if not SETTINGS.advance_recurring:
		return
	due = frappe.get_all(
		"Mit Stewardship Recurring Donation",
		filters={"status": "Active", "next_payment_date": ["<=", today()]},
		pluck="name",
	)
	for name in due:
		doc = frappe.get_doc("Mit Stewardship Recurring Donation", name)
		doc.advance_next_payment()


def get_permission_query_conditions(user: str) -> str:
	"""Limit Missionary role users to recurring donations for their own missionary."""
	if "System Manager" in frappe.get_roles(user):
		return ""
	if "Missionary" not in frappe.get_roles(user):
		return ""
	missionary = frappe.db.get_value("Mit Directory Missionaries", {"user": user}, "name")
	if not missionary:
		return "1=0"
	return f"`tabMit Stewardship Recurring Donation`.`missionary` = {frappe.db.escape(missionary)}"


def has_permission(doc, user: str, permission_type: str = "read") -> bool:
	"""Allow Missionary role only for records linked to their missionary."""
	if "System Manager" in frappe.get_roles(user):
		return True
	missionary = frappe.db.get_value("Mit Directory Missionaries", {"user": user}, "name")
	return doc.missionary == missionary
