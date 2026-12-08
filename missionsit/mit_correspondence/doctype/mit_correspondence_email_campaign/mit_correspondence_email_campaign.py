# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Email Campaign: a bulk email sent to a Supporter Group."""

import frappe
from frappe.model.document import Document


class MitCorrespondenceEmailCampaign(Document):
	"""A bulk email sent to a Supporter Group."""

	def validate(self):
		if self.status == "Scheduled" and not self.scheduled_date:
			frappe.throw(frappe._("Set a Scheduled Date before marking the campaign Scheduled."))
		self.validate_supporter_group()

	def validate_supporter_group(self):
		"""A campaign goes only to a Supporter Group of its own missionary. A Missionary reads only their
		own groups and supporters (missionsit.missionary_scope), so a campaign must not reach another
		missionary's supporters through the group it names."""
		if not self.supporter_group:
			return
		group_missionary = frappe.db.get_value(
			"Mit Contacts Supporter Group", self.supporter_group, "missionary"
		)
		if not self.missionary:
			self.missionary = group_missionary
		elif group_missionary != self.missionary:
			frappe.throw(
				frappe._("Supporter Group {0} belongs to another missionary.").format(self.supporter_group),
				frappe.PermissionError,
			)

	@frappe.whitelist(methods=["POST"])
	def send_now(self) -> dict:
		"""Send this campaign to its Supporter Group immediately. Returns a *count* dict. Sends messages."""
		self.load_from_db()
		self.check_permission("write")
		if self.status == "Sent":
			frappe.throw(frappe._("This campaign has already been sent."))
		self.validate_supporter_group()
		recipients = self._collect_recipients()
		if not recipients:
			frappe.throw(frappe._("No recipients with email consent in {0}.").format(self.supporter_group))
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
		"""Return supporter emails for the linked group's missionary, scoped to those with email consent."""
		if not self.supporter_group:
			return []
		group_missionary = frappe.db.get_value("Mit Contacts Supporter Group", self.supporter_group, "missionary")
		if not group_missionary:
			return []
		rows = frappe.get_all(
			"Mit Contacts Supporter",
			filters={"missionary": group_missionary, "consent_email": 1},
			pluck="email",
		)
		return [row for row in rows if row]
