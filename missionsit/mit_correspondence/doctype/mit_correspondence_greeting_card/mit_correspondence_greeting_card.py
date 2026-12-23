# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Greeting Card: a card to one supporter for a birthday, an anniversary, Christmas or another occasion.

For a birthday or an anniversary the occasion date comes from the supporter. The Send By Date is a few days
before it for a card by post, so the card arrives in time. The first time a card is marked Sent it writes one
Correspondence Log entry. The card belongs to its missionary, and the supporter must be theirs
(missionsit.missionary_scope).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, getdate, today

from missionsit.missionary_scope import check_contact_in_reach
from missionsit.mit_prayer_wall.nations import get_next_day

SUPPORTER = "Mit Contacts Supporter"
LOG = "Mit Correspondence Log"
# Days a posted card takes to arrive.
POST_DAYS = 5
FROM_SUPPORTER = {"Birthday": "birthday", "Anniversary": "anniversary"}
LOG_TYPE = {"Email": "Email", "Card by Post": "Thank You Card", "By Hand": "Visit"}


class MitCorrespondenceGreetingCard(Document):
	"""One greeting card to one supporter."""

	def validate(self):
		check_contact_in_reach(self.missionary, self.supporter)
		if self.status != "Skipped" and frappe.db.get_value(SUPPORTER, self.supporter, "status") == (
			"Do Not Contact"
		):
			frappe.throw(_("{0} is marked Do Not Contact.").format(self.supporter_name or self.supporter))
		self._fill_dates()
		if self.status == "Sent":
			self.sent_on = self.sent_on or today()
		else:
			self.sent_on = None

	def on_update(self):
		if self.status == "Sent" and not self.correspondence_log:
			self.db_set("correspondence_log", self._log(), update_modified=False)

	def _fill_dates(self) -> None:
		"""The occasion date from the supporter, then the Send By date from the occasion date. Both are worked
		out again when what they came from changes, unless the user sets them in the same save."""
		is_other_day = self._is_other_day()
		if is_other_day and not self.has_value_changed("occasion_date"):
			self.occasion_date = None
		field = FROM_SUPPORTER.get(self.occasion)
		if field and not self.occasion_date:
			day = frappe.db.get_value(SUPPORTER, self.supporter, field)
			self.occasion_date = get_next_day(day, True) if day else None
		if is_other_day or (
			self.occasion_date
			and (self.has_value_changed("occasion_date") or self.has_value_changed("send_as"))
		):
			if not self.has_value_changed("send_by"):
				self.send_by = None
		if self.send_by:
			return
		if not self.occasion_date:
			frappe.throw(_("Enter the Occasion Date or the Send By Date."))
		lead = POST_DAYS if self.send_as == "Card by Post" else 0
		self.send_by = max(getdate(add_days(self.occasion_date, -lead)), getdate(today()))

	def _is_other_day(self) -> bool:
		"""Whether the card is now for another birthday or anniversary, or no longer for one."""
		before = self.get_doc_before_save()
		if not before or (before.occasion, before.supporter) == (self.occasion, self.supporter):
			return False
		return self.occasion in FROM_SUPPORTER or (
			before.occasion != self.occasion and before.occasion in FROM_SUPPORTER
		)

	def _log(self) -> str:
		return (
			frappe.get_doc(
				{
					"doctype": LOG,
					"missionary": self.missionary,
					"supporter": self.supporter,
					"correspondence_date": self.sent_on,
					"correspondence_type": LOG_TYPE.get(self.send_as, "Letter"),
					"direction": "Outgoing",
					"subject": _("Greeting card: {0}").format(_(self.occasion)),
					"notes": self.message,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)
