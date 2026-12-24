# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

"""Prayer Update: news for a prayer team. Email to team sends it, and only that marks it Sent."""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_prayer_wall.doctype.mit_prayer_alert.mit_prayer_alert import (
	get_link_options,
	get_reachable_people,
)
from missionsit.mit_prayer_wall.people import check_same_missionary
from missionsit.pictures import publish_pictures

UPDATE = "Mit Prayer Update"


class MitPrayerUpdate(Document):
	"""News from a missionary for the people who pray."""

	def validate(self):
		check_same_missionary(
			self, "Mit Prayer Team", "prayer_team", _("Choose a prayer team of the same missionary.")
		)
		check_same_missionary(
			self, "Mit Prayer Request", "prayer_request", _("Choose a prayer request of the same missionary.")
		)
		before = self.get_doc_before_save()
		if before and before.status != self.status and not self.flags.status_change:
			frappe.throw(_("Use Email to team to send the update."))

	def send(self) -> int:
		"""Email the update to each member of the prayer team, and return how many it reached."""
		if not self.prayer_team:
			frappe.throw(_("Choose the prayer team to send the update to."))
		if not self.body:
			frappe.throw(_("Write the update before you send it."))
		people = get_reachable_people(self.prayer_team)
		publish_pictures(self)
		for person in people:
			frappe.sendmail(
				recipients=[person["email"]],
				subject=self.update_title,
				message=self.body,
				reference_doctype=self.doctype,
				reference_name=self.name,
				**get_link_options(person),
			)
		self.status = "Sent"
		self.flags.status_change = True
		self.save()
		return len(people)


@frappe.whitelist(methods=["POST"])
def send_update(name: str) -> int:
	"""Email the update *name* to its prayer team, and return how many it reached. Changes data."""
	doc = frappe.get_doc(UPDATE, name)
	doc.check_permission("write")
	return doc.send()
