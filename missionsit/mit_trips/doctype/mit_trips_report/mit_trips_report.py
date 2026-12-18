# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Trip Report: the debrief after a trip, with what the team did, its numbers and its stories.

A trip has one report. Its figures use the same measures as a missionary's Ministry Goals (salvations,
baptisms and the rest), with a few that only trips count, such as people served and Bibles given. When it
is marked Final, the trip's prayer partners get a thank-you with its numbers (mit_trips_prayer_partner.py).
"""

import frappe
from frappe.model.document import Document

from missionsit.mit_trips.doctype.mit_trips_prayer_partner.mit_trips_prayer_partner import thank_partners
from missionsit.mit_trips.doctype.mit_trips_update.mit_trips_update import check_trip_in_reach


class MitTripsReport(Document):
	"""The debrief after a trip."""

	def validate(self):
		check_trip_in_reach(self.trip)
		measures = [row.measure for row in self.get("figures") or []]
		repeated = sorted({m for m in measures if measures.count(m) > 1})
		if repeated:
			frappe.throw(frappe._("Count each measure once: {0}.").format(", ".join(repeated)))

	def on_update(self):
		before = self.get_doc_before_save()
		if self.status == "Final" and (not before or before.status != "Final"):
			thank_partners(self)
