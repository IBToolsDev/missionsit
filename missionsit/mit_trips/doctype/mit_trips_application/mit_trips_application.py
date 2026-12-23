# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Trip Application: a request from someone who wants to join a Trip."""

import frappe
from frappe.model.document import Document

PARTICIPANT = "Mit Trips Participant"


class MitTripsApplication(Document):
	"""A request from someone who wants to join a Trip."""

	def validate(self):
		if self.email:
			frappe.utils.validate_email_address(self.email, throw=True)

	def on_update(self):
		if self.has_value_changed("status") and self.status == "Accepted":
			self._promote_to_participant()

	def _promote_to_participant(self):
		"""Put the applicant on the team, and say what was done. A family may share one email, so the
		participant of this application is the one with the same email and name."""
		given = {
			"phone": self.phone,
			"date_of_birth": self.date_of_birth,
			"emergency_contact_name": self.emergency_contact,
		}
		participant = self._get_participant()
		if participant:
			done = frappe._("{0} is already on the team.")
			if participant.status in ("Applied", "Dropped"):
				participant.status = "Accepted"
				done = frappe._("{0} is on the team as Accepted now.")
			participant.update({field: value for field, value in given.items() if not participant.get(field)})
			participant.save(ignore_permissions=True)
		else:
			participant = frappe.get_doc(
				{
					"doctype": PARTICIPANT,
					"trip": self.trip,
					"full_name": self.applicant_name,
					"email": self.email,
					"status": "Accepted",
					**given,
				}
			).insert(ignore_permissions=True)
			done = frappe._("Added {0} to the team.")
		frappe.msgprint(done.format(participant.full_name), alert=True)

	def _get_participant(self):
		"""The trip's participant with this application's email and name, or None."""
		name = (self.applicant_name or "").strip().casefold()
		for found in frappe.get_all(
			PARTICIPANT, filters={"trip": self.trip, "email": self.email}, fields=["name", "full_name"]
		):
			if (found.full_name or "").strip().casefold() == name:
				return frappe.get_doc(PARTICIPANT, found.name)
		return None
