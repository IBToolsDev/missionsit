# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Announcement: a banner across the top of the web app between two dates."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

from missionsit.mit_web_app.doctype.mit_web_app_page.mit_web_app_page import check_link


class MitWebAppAnnouncement(Document):
	"""A banner across the top of the web app."""

	def validate(self):
		if self.ends_on and self.starts_on and getdate(self.ends_on) < getdate(self.starts_on):
			frappe.throw(_("{0} cannot be before {1}.").format(_("Ends On"), _("Starts On")))
		if self.link_url and not self.link_label:
			frappe.throw(_("Add a link label, so visitors know where the link goes."))
		check_link(self, "link_url")
