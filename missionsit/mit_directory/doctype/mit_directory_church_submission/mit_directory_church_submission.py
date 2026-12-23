# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import now_datetime

from missionsit.missionary_scope import ADMIN_ROLES

PENDING = "Pending Review"


class MitDirectoryChurchSubmission(Document):
	def validate(self):
		self._stamp_review()
		# A church in a restricted country is Private, and only its country tells.
		if self.status == "Approved" and not self.church and not self.country:
			frappe.throw(_("Set the country before you approve this church."))

	def _stamp_review(self):
		"""Every submission waits for a review, and only an admin reviews it."""
		before = self.get_doc_before_save()
		self.status = self.status or PENDING
		if self.status == (before.status if before else PENDING):
			return
		if not set(ADMIN_ROLES) & set(frappe.get_roles()):
			frappe.throw(_("Only an admin can review a church submission."), frappe.PermissionError)
		is_reviewed = self.status != PENDING
		self.reviewed_by = frappe.session.user if is_reviewed else None
		self.reviewed_on = now_datetime() if is_reviewed else None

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
			self.db_set("church", church.name)
