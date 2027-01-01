# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church import runs_directory


class MitDirectoryChurchSubmission(Document):
	def before_insert(self):
		"""Only an admin approves a church, so what anyone else sends in waits for a review."""
		if not runs_directory():
			self.status = "Pending Review"
			self.church = self.reviewed_by = self.reviewed_on = None

	def validate(self):
		before = self.get_doc_before_save()
		if before and before.status != self.status and not runs_directory():
			frappe.throw(_("Only an admin can review a church."), frappe.PermissionError)
		# A church in a restricted country is Private, and only its country tells.
		if self.status == "Approved" and not self.church and not self.country:
			frappe.throw(_("Set the country before you approve this church."))

	def on_update(self):
		# Nothing reaches the public directory directly: a submission
		# becomes a Church only when a reviewer marks it Approved.
		# The new record starts as Unknown — being listed is not the
		# same as being verified; verification is a separate act.
		if self.status == "Approved" and not self.church:
			church = frappe.get_doc(
				{
					"doctype": "Mit Directory Church",
					"church_name": self.church_name,
					"pastor_name": self.pastor_name,
					"affiliation": self.affiliation,
					"country": self.country,
					"address_line": self.address_line,
					"city": self.city,
					"state_province": self.state_province,
					"postal_code": self.postal_code,
					"phone": self.phone,
					"email": self.email,
					"website": self.website,
					"service_times": self.service_times,
					"language": self.language,
					"status": "Unknown",
					"data_source": self.source,
				}
			)
			church.insert(ignore_permissions=True)
			frappe.db.set_value(
				"Mit Directory Church Submission",
				self.name,
				{
					"church": church.name,
					"reviewed_by": frappe.session.user,
					"reviewed_on": now_datetime(),
				},
			)
