# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Agency Statement: the monthly statement from a missionary's agency, checked against the gifts recorded
here.

It works out what is left for ministry after the fee, salary and other deductions, and the difference
between the support the agency received and the gifts recorded here, so a gift missing on either side
shows. That is worked out again whenever a gift in its period is recorded, corrected or deleted, and leaves out
gifts in other currencies. It posts nothing to the General Ledger: the gifts it covers already post their own lines.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate

from missionsit.module_home import left_out_text, sum_in_currency

DONATION = "Mit Stewardship Donation"
STATEMENT = "Mit Stewardship Agency Statement"


class MitStewardshipAgencyStatement(Document):
	"""A monthly statement from the agency."""

	def onload(self):
		self.set_onload("left_out", left_out_text(self.get_recorded_gifts()[1]))

	def validate(self):
		if getdate(self.to_date) < getdate(self.from_date):
			frappe.throw(_("{0} cannot be before {1}.").format(_("To"), _("From")))
		deductions = flt(self.admin_fee) + flt(self.salary_paid) + flt(self.other_deductions)
		self.net_to_ministry = flt(self.support_received) - deductions
		self.compare()

	def compare(self) -> None:
		self.recorded_gifts = self.get_recorded_gifts()[0]
		self.difference = flt(self.support_received) - self.recorded_gifts

	def get_recorded_gifts(self) -> tuple[float, int]:
		"""What the gifts of the period add up to in the statement's currency, and how many in another one are
		left out."""
		if not (self.missionary and self.from_date and self.to_date):
			return 0, 0
		return sum_in_currency(
			frappe.get_all(
				DONATION,
				filters={
					"missionary": self.missionary,
					"donation_date": ["between", [self.from_date, self.to_date]],
				},
				fields=["amount", "currency"],
				as_list=True,
			),
			self.currency,
		)


def refresh_statement(name: str) -> None:
	"""Compare the statement *name* with the gifts again."""
	doc = frappe.get_doc(STATEMENT, name)
	doc.compare()
	doc.db_set(
		{"recorded_gifts": doc.recorded_gifts, "difference": doc.difference},
		update_modified=False,
	)


def refresh_for_gift(doc, method=None) -> None:
	"""on_update and after_delete of a gift: compare again the statements whose period it is in, or was in."""
	before = doc.get_doc_before_save()
	names = set()
	for gift in filter(None, (doc, before)):
		if gift.missionary and gift.donation_date:
			names.update(
				frappe.get_all(
					STATEMENT,
					filters={
						"missionary": gift.missionary,
						"from_date": ["<=", gift.donation_date],
						"to_date": [">=", gift.donation_date],
					},
					pluck="name",
				)
			)
	for name in names:
		refresh_statement(name)
