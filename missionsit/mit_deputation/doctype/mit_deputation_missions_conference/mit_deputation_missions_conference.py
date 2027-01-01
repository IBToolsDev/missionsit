# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Missions Conference: a church's yearly conference, several days and several missionaries.

Unlike a Sunday visit, a conference has dates to apply by and is often booked a year ahead, so
it is kept on its own, from first thought to attended.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from missionsit.mit_deputation import permissions


class MitDeputationMissionsConference(Document):
	"""One missions conference a missionary is considering, applying to or attending."""

	def validate(self):
		permissions.set_own_missionary(self)
		if self.start_date and self.end_date and getdate(self.end_date) < getdate(self.start_date):
			frappe.throw(_("The conference cannot end before it starts."))
		if not self.end_date:
			self.end_date = self.start_date
