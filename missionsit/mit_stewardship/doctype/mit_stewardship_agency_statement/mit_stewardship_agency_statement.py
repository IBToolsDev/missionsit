# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Agency Statement: the monthly statement from a missionary's agency, checked against the gifts recorded
here.

It works out what is left for ministry after the fee, salary and other deductions, and the difference
between the support the agency received and the gifts recorded here, so a gift missing on either side
shows; it follows each gift that is recorded, corrected or deleted later. Gifts in another currency than the
statement's are not counted. It posts nothing to the General Ledger: the gifts it covers already post their
own lines.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from missionsit.module_home import sum_in_currency

DONATION = "Mit Stewardship Donation"
STATEMENT = "Mit Stewardship Agency Statement"


class MitStewardshipAgencyStatement(Document):
	"""A monthly statement from the agency."""

	def validate(self):
		if getdate(self.to_date) < getdate(self.from_date):
			frappe.throw(_("{0} cannot be before {1}.").format(_("To"), _("From")))
		deductions = flt(self.admin_fee) + flt(self.salary_paid) + flt(self.other_deductions)
		self.net_to_ministry = flt(self.support_received) - deductions
		self.compare_with_gifts()

	def compare_with_gifts(self) -> None:
		"""The gifts recorded here for the missionary in the period, and what the agency received beyond them."""
		gifts = frappe.get_all(
			DONATION,
			filters={
				"missionary": self.missionary,
				"donation_date": ["between", [self.from_date, self.to_date]],
			},
			fields=["amount", "currency"],
			as_list=True,
		)
		self.recorded_gifts, self.gifts_left_out = sum_in_currency(gifts, self.currency)
		self.difference = flt(self.support_received) - self.recorded_gifts


def refresh_for_gift(doc, method=None) -> None:
	"""on_update and after_delete of a gift: compare again the statements that cover it, and those that
	covered it before under another missionary or date."""
	names = set()
	for gift in filter(None, (doc.get_doc_before_save(), doc)):
		covers_gift = {
			"missionary": gift.missionary,
			"from_date": ["<=", gift.donation_date],
			"to_date": [">=", gift.donation_date],
		}
		names.update(frappe.get_all(STATEMENT, filters=covers_gift, pluck="name"))
	for name in names:
		statement = frappe.get_doc(STATEMENT, name)
		statement.compare_with_gifts()
		found = {field: statement.get(field) for field in ("recorded_gifts", "gifts_left_out", "difference")}
		statement.db_set(found, update_modified=False)
