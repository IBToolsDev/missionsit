# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Document records in the Missionary module."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


class MitMissionaryDocument(Document):
	"""Document: a passport, visa, permit, licence or certificate that a missionary holds, with its expiry date."""

	def validate(self):
		if self.issue_date and self.expiry_date and getdate(self.expiry_date) < getdate(self.issue_date):
			frappe.throw(_("The Expiry Date must be after the Issue Date."))
