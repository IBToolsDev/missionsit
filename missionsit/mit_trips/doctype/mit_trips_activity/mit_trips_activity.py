# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Trip Activity: one ministry activity on a trip, such as a children's lesson, a work project or a clinic,
with its plan, who leads it and the materials it needs.

An activity is Ready when its plan is written and every material is ready; marking it Ready before then is
refused. Activities in the next two weeks that are not Ready show on the Trips home. Its trip's missionary
decides who reaches it.
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_trips.doctype.mit_trips_update.mit_trips_update import check_on_trip, check_trip_in_reach


class MitTripsActivity(Document):
	"""One ministry activity on a trip."""

	def validate(self):
		check_trip_in_reach(self.trip)
		check_on_trip([self.leader], self.trip)
		if self.status == "Ready":
			waiting = [row.item for row in self.get("materials") or [] if not row.ready]
			if waiting:
				frappe.throw(
					_("Not ready yet: {0}. Tick each material when you have it.").format(", ".join(waiting))
				)
			if not frappe.utils.strip_html(self.plan or "").strip():
				frappe.throw(_("Write the plan before marking the activity Ready."))
