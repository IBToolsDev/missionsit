# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Mark the trip reminders whose day has come as sent.

Reminders now go out when their day has been reached and the participant has no mark yet. Without the marks,
the first run after the update would email the team of every trip that is close."""

import frappe
from frappe.utils import add_days, getdate

from missionsit.mit_trips.doctype.mit_trips_participant.mit_trips_participant import get_payment_schedule
from missionsit.mit_trips.reminders import ON_TEAM, PARTICIPANT, SETTINGS, TRIP


def execute():
	today = getdate()
	first = max(SETTINGS.first_reminder_days, SETTINGS.second_reminder_days)
	until = getdate(add_days(today, SETTINGS.payment_notice_days))
	for trip in frappe.get_all(
		TRIP,
		filters={"send_reminders": 1, "status": ["!=", "Cancelled"], "start_date": ["is", "set"]},
		fields=["name", "start_date"],
	):
		team = {"trip": trip.name, "status": ["in", ON_TEAM]}
		if 0 <= (getdate(trip.start_date) - today).days <= first:
			frappe.db.set_value(PARTICIPANT, team, "requirements_reminded_on", today, update_modified=False)
		coming = [
			getdate(row.due_date)
			for row in get_payment_schedule(trip.name)
			if today <= getdate(row.due_date) <= until
		]
		if coming:
			frappe.db.set_value(PARTICIPANT, team, "payment_reminded_for", max(coming), update_modified=False)
