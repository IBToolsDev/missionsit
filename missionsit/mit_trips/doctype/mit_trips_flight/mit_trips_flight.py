# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Group Flight: one group booking of flights for a trip's team, with its legs and passengers.

A new booking lists the trip's team as passengers. When it is saved, each passenger's travel details follow
it: an outbound booking gives them their arrival flight and time (the last leg), a return booking their
departure flight and time (the first leg). So the Trip Manifest reads from one place. A held booking whose
Ticket By day is near shows on the Trips home. Its trip's missionary decides who reaches it. A booking that
is cancelled or deleted, or a passenger taken off it, takes those details back. Times are local to each
airport.
"""

from datetime import timedelta
from itertools import pairwise

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import get_datetime

from missionsit.mit_trips.doctype.mit_trips_update.mit_trips_update import check_on_trip, check_trip_in_reach

PARTICIPANT = "Mit Trips Participant"
FLIGHT = "Mit Trips Flight"
ON_TEAM = ("Accepted", "Confirmed", "Completed")
# The largest difference between two clocks on earth.
MOST_HOURS_BACK = 26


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
		if before := self.get_doc_before_save():
			before.take_back_travel()
		self.give_travel_to_passengers()

	def after_delete(self):
		self.take_back_travel()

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
		"""Put the legs in the order flown, and check that each leaves after the one before it lands."""
		# A connection across the date line may leave at an earlier local time than the leg before it, so
		# legs that already follow each other stay as entered.
		if any(
			get_datetime(leg.departs) < get_datetime(before.arrives or before.departs)
			for before, leg in pairwise(self.legs)
		):
			self.legs.sort(key=lambda leg: get_datetime(leg.departs))
		for i, leg in enumerate(self.legs, start=1):
			leg.idx = i
		landed = None
		for leg in self.legs:
			if leg.arrives:
				self.check_landing(leg)
			if landed and get_datetime(leg.departs) < landed:
				frappe.throw(
					_("Flight {0} leaves before the flight before it lands.").format(leg.flight_number)
				)
			landed = get_datetime(leg.arrives) if leg.arrives else None

	def check_landing(self, leg) -> None:
		"""Refuse a landing no time zone explains, and warn of one earlier by the clock than the departure."""
		back = get_datetime(leg.departs) - get_datetime(leg.arrives)
		if back > timedelta(hours=MOST_HOURS_BACK):
			frappe.throw(_("Flight {0} must land after it leaves.").format(leg.flight_number))
		if back >= timedelta():
			frappe.msgprint(
				_(
					"Flight {0} lands at an earlier time than it leaves. Check that both are local times."
				).format(leg.flight_number),
				indicator="orange",
				alert=True,
			)

	def get_travel(self) -> dict:
		"""The arrival or departure this booking gives each passenger; empty when it gives none."""
		if self.status == "Cancelled" or not self.legs or self.direction not in ("Outbound", "Return"):
			return {}
		outbound = self.direction == "Outbound"
		leg = self.legs[-1] if outbound else self.legs[0]
		flight = " ".join(part for part in (self.airline, leg.flight_number) if part)
		if outbound:
			return {"arrival_flight": flight, "arrival_time": leg.arrives or leg.departs}
		return {"departure_flight": flight, "departure_time": leg.departs}

	def give_travel_to_passengers(self) -> None:
		"""Set each passenger's arrival or departure from this booking."""
		if travel := self.get_travel():
			for row in self.passengers:
				frappe.db.set_value(PARTICIPANT, row.participant, travel)

	def take_back_travel(self) -> None:
		"""Empty the travel details that still hold what this version of the booking gave, and give those of
		another booking of the passenger. What a leader typed since stays."""
		travel = self.get_travel()
		if not travel:
			return
		flight_field, time_field = travel
		for row in self.passengers:
			held = frappe.db.get_value(PARTICIPANT, row.participant, list(travel), as_dict=True)
			if (
				held
				and held[flight_field] == travel[flight_field]
				and held[time_field]
				and get_datetime(held[time_field]) == get_datetime(travel[time_field])
			):
				frappe.db.set_value(PARTICIPANT, row.participant, dict.fromkeys(travel))
				self.give_travel_of_other_booking(row.participant)

	def give_travel_of_other_booking(self, participant: str) -> None:
		"""Set *participant*'s travel from the booking saved last, of the others in this direction."""
		for name in frappe.get_all(
			"Mit Trips Flight Passenger",
			filters={"participant": participant, "parenttype": FLIGHT, "parent": ["!=", self.name]},
			pluck="parent",
			order_by="modified desc",
		):
			other = frappe.get_doc(FLIGHT, name)
			if other.direction == self.direction and (travel := other.get_travel()):
				frappe.db.set_value(PARTICIPANT, participant, travel)
				return
