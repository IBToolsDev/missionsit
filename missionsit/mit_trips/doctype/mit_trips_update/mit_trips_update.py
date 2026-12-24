# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Trip Update: news and prayer requests from a trip, before it leaves or from the field.

It is written in the Editor like a prayer letter (registered by the `mit_letter_editor` hook in hooks.py)
and is published on the web at /trip-update/<web id>. Its missionary comes from the trip, so a missionary
reads only the updates of their own trips. When it is marked Sent, the trip's prayer partners get it by
email, once (mit_trips_prayer_partner.py).
"""

import frappe
from frappe.model.document import Document

from missionsit.mit_configs.editor import renderer
from missionsit.mit_trips.doctype.mit_trips_prayer_partner.mit_trips_prayer_partner import (
	get_partners_to_email,
	send_update_to_partners,
)
from missionsit.module_home import plural
from missionsit.pictures import publish_shown_pictures


class MitTripsUpdate(Document):
	"""News and prayer requests from a trip."""

	def validate(self):
		check_trip_in_reach(self.trip)
		check_on_trip([self.participant], self.trip)
		if self.publish_on_web and not self.web_id:
			self.web_id = renderer.new_web_id()

	def on_update(self):
		publish_shown_pictures(self)
		if self.status == "Sent" and not self.partners_emailed_on:
			self.email_partners()

	def email_partners(self) -> None:
		"""Send the update to the prayer partners and say to how many. When none of the emails went out, it is
		not marked as emailed, so the next save tries again."""
		sent = send_update_to_partners(self)
		if not sent and get_partners_to_email(self.trip):
			frappe.msgprint(
				frappe._("No prayer partner got the update. Saving it again tries once more."),
				indicator="orange",
			)
			return
		self.db_set("partners_emailed_on", frappe.utils.now_datetime(), update_modified=False)
		if sent:
			frappe.msgprint(
				plural(
					sent,
					frappe._("The update went to 1 prayer partner."),
					frappe._("The update went to {0} prayer partners."),
				),
				alert=True,
			)


def check_trip_in_reach(trip: str | None) -> None:
	"""Refuse a trip the user cannot read. A link field checks only that the trip exists."""
	if trip and not frappe.has_permission("Mit Trips", "read", doc=trip):
		frappe.throw(frappe._("You cannot write about {0}.").format(trip), frappe.PermissionError)


def check_on_trip(participants: list[str | None], trip: str | None) -> None:
	"""Refuse any of *participants* who is not on *trip*."""
	names = {name for name in participants if name}
	if not names:
		return
	on_trip = set(
		frappe.get_all(
			"Mit Trips Participant", filters={"name": ["in", list(names)], "trip": trip}, pluck="name"
		)
	)
	for name in sorted(names - on_trip):
		person = frappe.db.get_value("Mit Trips Participant", name, "full_name") or name
		frappe.throw(frappe._("{0} is not on this trip.").format(person))
