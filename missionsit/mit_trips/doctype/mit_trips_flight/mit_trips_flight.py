# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Group Flight: one group booking of flights for a trip's team, with its legs and passengers.

A new booking lists the trip's team as passengers. When it is saved, each passenger's travel details follow
it: an outbound booking gives them their arrival flight and time (the last leg), a return booking their
departure flight and time (the first leg). So the Trip Manifest reads from one place. A held booking whose
Ticket By day is near shows on the Trips home. Its trip's missionary decides who reaches it.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime

from missionsit.mit_trips.doctype.mit_trips_update.mit_trips_update import check_on_trip, check_trip_in_reach

PARTICIPANT = "Mit Trips Participant"
ON_TEAM = ("Accepted", "Confirmed", "Completed")


class MitTripsFlight(Document):
	"""One group booking of flights for a trip's team."""

	def validate(self):
		check_trip_in_reach(self.trip)
		if self.is_new() and not self.get("passengers"):
			self.add_team()
		passengers = [row.participant for row in self.get("passengers") or []]
		check_on_trip(passengers, self.trip)
		if len(passengers) != len(set(passengers)):
			frappe.throw(_("Each team member is on a booking once."))
		self.check_legs()

	def on_update(self):
		if self.status != "Cancelled":
			self.give_travel_to_passengers()

	def add_team(self) -> None:
		"""List the trip's team as passengers."""
		# Frappe fetches linked values before validate, so the name is copied here.
		for person in frappe.get_all(
			PARTICIPANT,
			filters={"trip": self.trip, "status": ["in", ON_TEAM]},
			fields=["name", "full_name"],
			order_by="full_name asc",
		):
			self.append("passengers", {"participant": person.name, "full_name": person.full_name})

	def check_legs(self) -> None:
		"""Each leg lands after it leaves, and leaves after the leg before it lands."""
		self.legs.sort(key=lambda leg: get_datetime(leg.departs))
		for i, leg in enumerate(self.legs, start=1):
			leg.idx = i
		landed = None
		for leg in self.legs:
			if leg.arrives and get_datetime(leg.arrives) <= get_datetime(leg.departs):
				frappe.throw(_("Flight {0} must land after it leaves.").format(leg.flight_number))
			if landed and get_datetime(leg.departs) < landed:
				frappe.throw(
					_("Flight {0} leaves before the flight before it lands.").format(leg.flight_number)
				)
			landed = get_datetime(leg.arrives) if leg.arrives else None

	def give_travel_to_passengers(self) -> None:
		"""Set each passenger's arrival or departure from this booking."""
		if not self.legs or self.direction not in ("Outbound", "Return"):
			return
		outbound = self.direction == "Outbound"
		leg = self.legs[-1] if outbound else self.legs[0]
		flight = " ".join(part for part in (self.airline, leg.flight_number) if part)
		if outbound:
			values = {"arrival_flight": flight, "arrival_time": leg.arrives or leg.departs}
		else:
			values = {"departure_flight": flight, "departure_time": leg.departs}
		for row in self.passengers:
			frappe.db.set_value(PARTICIPANT, row.participant, values)
