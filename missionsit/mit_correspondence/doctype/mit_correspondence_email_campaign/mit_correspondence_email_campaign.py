# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Email Campaign: a bulk email from a missionary to their supporters who gave email consent, or to the
members of one of their mailing lists who gave it."""

import frappe
from frappe.model.document import Document

from missionsit.mit_configs.editor import renderer
from missionsit.mit_correspondence.doctype.mit_correspondence_mailing_list.mit_correspondence_mailing_list import (
	get_member_supporters,
)
from missionsit.mit_correspondence.unsubscribe import SUPPORTER, get_unsubscribe_options
from missionsit.pictures import publish_pictures

LIST = "Mit Correspondence Mailing List"
LETTER = "Mit Correspondence Prayer Letter"
NEWSLETTER = "Mit Correspondence Newsletter"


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
		if (
			self.prayer_letter
			and frappe.db.get_value(LETTER, self.prayer_letter, "missionary") != self.missionary
		):
			frappe.throw(frappe._("Choose a prayer letter of the same missionary."))
		if self.prayer_letter and self.newsletter:
			frappe.throw(frappe._("Send either a prayer letter or a newsletter, not both."))
		if (
			self.newsletter
			and frappe.db.get_value(NEWSLETTER, self.newsletter, "missionary") != self.missionary
		):
			frappe.throw(frappe._("Choose a newsletter of the same missionary."))

	@frappe.whitelist(methods=["POST"])
	def send_now(self) -> dict:
		"""Send this campaign to its missionary's supporters now. Returns a *count* dict. Sends messages."""
		self.load_from_db()
		self.check_permission("write")
		if self.status == "Sent":
			frappe.throw(frappe._("This campaign has already been sent."))
		if not self.missionary:
			frappe.throw(frappe._("Set the Missionary before you send the campaign."))
		recipients = self._collect_recipient_rows()
		if not recipients:
			self._refuse_without_readers()
		publish_pictures(frappe.get_doc(*self._linked()) if self._linked() else self)
		message, fields = self.get_message(), self._merge_fields()
		for row in recipients:
			names = {"first_name": row.first_name, "full_name": row.full_name}
			frappe.sendmail(
				recipients=[row.email],
				subject=renderer.apply_text_merge(self.subject or self.title, names, fields),
				message=renderer.apply_merge(message, names, fields),
				reference_doctype=self.doctype,
				reference_name=self.name,
				**get_unsubscribe_options(SUPPORTER, row.name, row.email),
			)
		# This counts as a change, so a form opened before it cannot set the campaign back to unsent.
		self.db_set({"status": "Sent", "sent_date": frappe.utils.now(), "recipients_count": len(recipients)})
		self._mark_letter_sent()
		return {"count": len(recipients)}

	def _refuse_without_readers(self) -> None:
		if self.mailing_list:
			list_name = frappe.db.get_value(LIST, self.mailing_list, "list_name")
			frappe.throw(
				frappe._("Nobody on the mailing list {0} has an email address and email consent.").format(
					list_name
				)
			)
		missionary = frappe.db.get_value(renderer.MISSIONARY, self.missionary, "missionary_name")
		frappe.throw(
			frappe._("No supporter of {0} has an email address and email consent.").format(missionary)
		)

	def _mark_letter_sent(self) -> None:
		"""Mark the linked letter Sent, dated today when it has no date: the Sending Plan finds it by both. Its
		last writer stays named, because only pictures that this person may open are published."""
		if not self._linked():
			return
		doctype, name = self._linked()
		date_field = renderer.get_config(doctype)["date_field"]
		date, writer = frappe.db.get_value(doctype, name, [date_field, "modified_by"])
		values = {"status": "Sent", date_field: date or frappe.utils.today()}
		frappe.db.set_value(doctype, name, values, modified_by=writer)

	def get_message(self) -> str:
		"""The email body: the linked Prayer Letter or Newsletter, else this campaign's own blocks, else its old
		content. Merge fields such as {first_name} are left in; send_now fills them in for each recipient."""
		if self._linked():
			doctype, name = self._linked()
			return renderer.render(frappe.get_doc(doctype, name), "email", fragment=True)
		if self.blocks:
			return renderer.render(self, "email", fragment=True)
		return self.content or ""

	def _linked(self) -> tuple[str, str] | None:
		"""The letter this campaign sends, as (doctype, name), or None when it sends its own blocks."""
		if self.prayer_letter:
			return LETTER, self.prayer_letter
		if self.newsletter:
			return NEWSLETTER, self.newsletter
		return None

	def _merge_fields(self) -> list[str]:
		doctype = (self._linked() or (self.doctype,))[0]
		return renderer.get_registry().get(doctype, {}).get("merge_fields") or []

	def _collect_recipients(self) -> list[str]:
		"""Emails of this campaign's missionary's supporters who gave email consent and are not marked Do Not
		Contact, only the mailing list's members when it names one."""
		return [row.email for row in self._collect_recipient_rows()]

	def _collect_recipient_rows(self) -> list[frappe._dict]:
		"""The same supporters as _collect_recipients, with the names that merge fields fill in. A supporter
		made from All Contacts has only a full name."""
		if not self.missionary:
			return []
		filters = {"missionary": self.missionary, "consent_email": 1, "status": ["!=", "Do Not Contact"]}
		if self.mailing_list:
			filters["name"] = ["in", get_member_supporters(self.mailing_list) or [""]]
		rows = frappe.get_all(SUPPORTER, filters=filters, fields=["name", "email", "first_name", "full_name"])
		for row in rows:
			row.first_name = row.first_name or (row.full_name or "").split(" ")[0]
		return [row for row in rows if row.email]
