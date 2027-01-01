# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""What every tentmaker list shares: each record is one tentmaker's, and links only to that tentmaker's work.

Resumes, applications, permits, credentials, contracts, companies, income, tax filings, security plans and
reports each name a Tentmaker. A Tentmaker reads only their own (missionsit.tentmaker_scope), and a
record cannot point at a job, skill, contract, company or resume of another tentmaker.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class TentmakerRecord(Document):
	"""A record of one tentmaker's work."""

	# Link fields that must name the same tentmaker's records; set by each list.
	linked: tuple[str, ...] = ()
	# (start field, end field) that must not run backwards; set by each list.
	date_range: tuple[str, str] | None = None

	def validate(self):
		self.check_linked_records()
		self.check_date_range()

	def check_linked_records(self) -> None:
		"""Refuse a job, skill, contract, company or resume that belongs to another tentmaker."""
		for fieldname in self.linked:
			value = self.get(fieldname)
			if not value:
				continue
			doctype = self.meta.get_field(fieldname).options
			if frappe.db.get_value(doctype, value, "tentmaker") != self.tentmaker:
				frappe.throw(
					_("{0} {1} belongs to another tentmaker.").format(
						_(self.meta.get_label(fieldname)), value
					),
					frappe.PermissionError,
				)

	def check_date_range(self) -> None:
		"""Refuse an end before its start."""
		if not self.date_range:
			return
		start, end = self.date_range
		if self.get(start) and self.get(end) and getdate(self.get(end)) < getdate(self.get(start)):
			frappe.throw(
				_("{0} cannot be before {1}.").format(
					_(self.meta.get_label(end)), _(self.meta.get_label(start))
				)
			)
