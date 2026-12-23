# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Residence records in the Missionary module."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today


class MitMissionaryResidence(Document):
	"""Residence: a home where a missionary lives on the field, with its lease and landlord."""

	def validate(self):
		if self.moved_in_on and self.moved_out_on and getdate(self.moved_out_on) < getdate(self.moved_in_on):
			frappe.throw(_("The Moved Out On date must be after the Moved In On date."))
		if self.moved_out_on and getdate(self.moved_out_on) <= getdate(today()):
			self.is_current = 0


def leave_moved_out_homes() -> None:
	"""Daily: untick Current Home on the residences whose Moved Out On date has come since they were saved, so
	that their lease no longer warns. Their modified stays."""
	residence = frappe.qb.DocType("Mit Missionary Residence")
	(
		frappe.qb.update(residence)
		.set(residence.is_current, 0)
		.where((residence.is_current == 1) & (residence.moved_out_on <= today()))
	).run()
