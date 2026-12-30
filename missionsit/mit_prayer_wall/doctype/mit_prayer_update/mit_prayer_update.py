# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Prayer Update: news or an answer to prayer for the people who pray for a missionary.

Email to team sends it to each member of its prayer team, and is what marks it Sent. A supporter is emailed only
with Email Consent (missionsit.mit_prayer_wall.doctype.mit_prayer_alert).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import escape_html, now_datetime, strip_html

from missionsit.mit_prayer_wall.doctype.mit_prayer_alert.mit_prayer_alert import (
	get_team_email_options,
	get_team_to_email,
)

UPDATE = "Mit Prayer Update"
TEAM = "Mit Prayer Team"
REQUEST = "Mit Prayer Request"


class MitPrayerUpdate(Document):
	"""News for the people who pray for a missionary."""

	def validate(self):
		before = self.get_doc_before_save()
		for field, doctype, message in (
			("prayer_team", TEAM, _("Choose a prayer team of the same missionary.")),
			("prayer_request", REQUEST, _("Choose a prayer request of the same missionary.")),
		):
			value = self.get(field)
			is_kept = before and (before.get(field), before.missionary) == (value, self.missionary)
			if value and not is_kept and frappe.db.get_value(doctype, value, "missionary") != self.missionary:
				frappe.throw(message)
		if before and before.status != self.status and not self.flags.status_change:
			frappe.throw(_("Use Email to team to send the update."))

	def send(self) -> int:
		"""Email the update to each member of the prayer team, and return how many it went to."""
		if not self.prayer_team:
			frappe.throw(_("Choose the prayer team to send the update to."))
		if not strip_html(self.body or "").strip():
			frappe.throw(_("Write the update before you send it."))
		people = get_team_to_email(self.prayer_team)
		missionary = frappe.db.get_value("Mit Directory Missionaries", self.missionary, "missionary_name")
		for person in people:
			greeting = _("Dear {0},").format(person["recipient_name"] or _("friend"))
			frappe.sendmail(
				recipients=[person["email"]],
				subject=self.update_title,
				message=f"<p>{escape_html(greeting)}</p>{self.body}<p>{escape_html(missionary)}</p>",
				reference_doctype=self.doctype,
				reference_name=self.name,
				**get_team_email_options(person),
			)
		self.status, self.sent_on, self.sent_count = "Sent", now_datetime(), len(people)
		self.flags.status_change = True
		self.save()
		return len(people)


@frappe.whitelist(methods=["POST"])
def send_update(name: str) -> int:
	"""Email the update *name* to its prayer team, and return how many it went to. Changes data."""
	doc = frappe.get_doc(UPDATE, name)
	doc.check_permission("write")
	return doc.send()
