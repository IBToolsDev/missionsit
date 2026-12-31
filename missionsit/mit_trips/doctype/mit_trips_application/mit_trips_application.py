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
		"""Put the applicant on the team with the details they gave, and say what was done. Somebody who is on
		the trip already keeps their record, and only its empty fields are filled."""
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
		"""The trip's participant with this application's email and name, or None. A family may share one
		email, so the email alone does not say who it is."""
		filters = {"trip": self.trip, "email": self.email or ["is", "not set"]}
		for found in frappe.get_all(PARTICIPANT, filters=filters, fields=["name", "full_name"]):
			if _same_name(found.full_name, self.applicant_name):
				return frappe.get_doc(PARTICIPANT, found.name)
		return None


def _same_name(first: str | None, second: str | None) -> bool:
	return " ".join((first or "").split()).casefold() == " ".join((second or "").split()).casefold()
