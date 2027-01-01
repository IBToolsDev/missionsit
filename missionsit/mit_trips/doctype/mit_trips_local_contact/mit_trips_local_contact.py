# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Local Contact: a person the team needs on the ground for one trip, such as the host pastor, a translator,
a driver or a doctor, with their phone and what they help with.

Those marked On the Emergency Card print with their phone on the trip's Emergency Card (see
missionsit.mit_trips.emergency). The contact belongs to its trip's missionary (missionsit.missionary_scope).
"""

import frappe
from frappe import _
from frappe.model.document import Document


class MitTripsLocalContact(Document):
	"""One local contact for one trip."""

	def validate(self):
		if self.on_emergency_card and not self.phone:
			frappe.throw(_("Add a phone number to put {0} on the Emergency Card.").format(self.full_name))
