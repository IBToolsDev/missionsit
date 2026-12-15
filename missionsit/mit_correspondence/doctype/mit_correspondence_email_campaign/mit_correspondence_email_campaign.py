# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Email Campaign: a bulk email from a missionary to their supporters who gave email consent, or to the
members of one of their mailing lists who gave it."""

import frappe
from frappe.model.document import Document

from missionsit.mit_correspondence.doctype.mit_correspondence_mailing_list.mit_correspondence_mailing_list import (
	get_member_supporters,
)

LIST = "Mit Correspondence Mailing List"


class MitCorrespondenceEmailCampaign(Document):
	"""A bulk email from a missionary to their supporters who gave email consent."""

	def validate(self):
		if self.status == "Scheduled" and not self.scheduled_date:
			frappe.throw(frappe._("Set a Scheduled Date before marking the campaign Scheduled."))
		if (
			self.mailing_list
			and frappe.db.get_value(LIST, self.mailing_list, "missionary") != self.missionary
		):
			frappe.throw(frappe._("Choose a mailing list of the same missionary."))

	@frappe.whitelist(methods=["POST"])
	def send_now(self) -> dict:
		"""Send this campaign to its missionary's supporters now. Returns a *count* dict. Sends messages."""
		self.load_from_db()
		self.check_permission("write")
		if self.status == "Sent":
			frappe.throw(frappe._("This campaign has already been sent."))
		if not self.missionary:
			frappe.throw(frappe._("Set the Missionary before you send the campaign."))
		recipients = self._collect_recipients()
		if not recipients:
			frappe.throw(frappe._("No supporters of {0} have email consent.").format(self.missionary))
		for email in recipients:
			frappe.sendmail(
				recipients=[email],
				subject=self.subject or self.title,
				message=self.content or "",
				reference_doctype=self.doctype,
				reference_name=self.name,
			)
		self.db_set("status", "Sent", update_modified=False)
		self.db_set("sent_date", frappe.utils.now(), update_modified=False)
		self.db_set("recipients_count", len(recipients), update_modified=False)
		return {"count": len(recipients)}

	def _collect_recipients(self) -> list[str]:
		"""Emails of this campaign's missionary's supporters who gave email consent and are not marked Do Not
		Contact, only the mailing list's members when it names one."""
		if not self.missionary:
			return []
		filters = {"missionary": self.missionary, "consent_email": 1, "status": ["!=", "Do Not Contact"]}
		if self.mailing_list:
			filters["name"] = ["in", get_member_supporters(self.mailing_list) or [""]]
		rows = frappe.get_all("Mit Contacts Supporter", filters=filters, pluck="email")
		return [row for row in rows if row]
