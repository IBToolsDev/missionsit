# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Trip reminders: the emails a trip's team gets, sent once a day by the scheduler.

- From 30 and from 7 days before the trip: the requirements a team member has not met yet, with what to pack.
- From 7 days before a payment is due: the amount still short, when their gifts do not cover it.
- After the trip ends: their own link to give feedback, once, within 30 days of the end.

Each is sent once. A team member who joins late, or whose day the job did not run, gets it the next day the
job runs; their record keeps what was sent.

Only trips with Send Reminders on, and team members with an email who are not marked Do Not Contact. The days
above are the standard ones: the Trips settings change them, and can turn every reminder off.
"""

import frappe
from frappe import _
from frappe.utils import add_days, escape_html, fmt_money, getdate

from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_trips.doctype.mit_trips_feedback.mit_trips_feedback import get_feedback_link
from missionsit.mit_trips.doctype.mit_trips_packing_list.mit_trips_packing_list import get_packing_items
from missionsit.mit_trips.doctype.mit_trips_participant.mit_trips_participant import (
	get_open_requirements,
	get_payment_progress,
	get_payment_schedule,
)

TRIP = "Mit Trips"
PARTICIPANT = "Mit Trips Participant"
ON_TEAM = ("Accepted", "Confirmed", "Completed")
SETTINGS = ModuleSettings("Mit Configs Trips Settings")


def send_reminders(on=None) -> int:
	"""Send the day's trip reminders and return how many emails went out. Run daily, unless the Trips
	settings turn reminders off."""
	if not SETTINGS.send_reminders:
		return 0
	day = getdate(on or frappe.utils.today())
	sent = 0
	for trip in frappe.get_all(
		TRIP,
		filters={"send_reminders": 1, "status": ["!=", "Cancelled"], "start_date": ["is", "set"]},
		fields=["name", "trip_name", "status", "start_date", "end_date", "currency", "packing_list"],
	):
		team = [p for p in _team(trip.name) if _may_contact(p)]
		if not team:
			continue
		sent += _requirements(trip, team, day)
		sent += _payments(trip, team, day)
		sent += _feedback(trip, team, day)
	return sent


def _team(trip: str) -> list:
	names = frappe.get_all(
		PARTICIPANT, filters={"trip": trip, "status": ["in", ON_TEAM], "email": ["is", "set"]}, pluck="name"
	)
	return [frappe.get_doc(PARTICIPANT, name) for name in names]


def _may_contact(participant) -> bool:
	"""False for a team member whose supporter record is marked Do Not Contact."""
	if not participant.supporter:
		return True
	return frappe.db.get_value("Mit Contacts Supporter", participant.supporter, "status") != "Do Not Contact"


def _requirements(trip, team, day) -> int:
	"""Remind each team member of what they have not met, once from each of the two reminder days before the
	trip. One who is past both gets one email."""
	start = getdate(trip.start_date)
	days_out = (start - day).days
	reached = [
		days for days in (SETTINGS.first_reminder_days, SETTINGS.second_reminder_days) if 0 < days_out <= days
	]
	if not reached or trip.status == "Completed":
		return 0
	due = [
		p
		for p in team
		if not p.requirements_reminded_on or (start - getdate(p.requirements_reminded_on)).days > min(reached)
	]
	packing = get_packing_items(trip.packing_list, for_team=False) if due else []
	sent = 0
	for participant in due:
		missing = get_open_requirements(participant, trip.end_date or trip.start_date)
		if not missing and not packing:
			continue
		if days_out == 1:
			body = [_("{0} leaves tomorrow.").format(escape_html(trip.trip_name))]
			subject = _("Tomorrow: {0}").format(trip.trip_name)
		else:
			body = [_("{0} leaves in {1} days.").format(escape_html(trip.trip_name), days_out)]
			subject = _("{0} days to {1}").format(days_out, trip.trip_name)
		if missing:
			body.append(_("Still to do:") + _list(missing))
		if packing:
			body.append(_("What to pack:") + _list(f"{i.item} ({i.quantity or 1})" for i in packing))
		sent += _remind(participant, subject, body, "requirements_reminded_on", day)
	return sent


def _payments(trip, team, day) -> int:
	"""Remind each team member of the next payment due in the next 7 days that their gifts will not cover."""
	schedule = get_payment_schedule(trip.name)
	until = getdate(add_days(day, SETTINGS.payment_notice_days))
	coming = [row for row in schedule if day <= getdate(row.due_date) <= until]
	sent = 0
	for participant in team:
		payment = _next_uncovered(participant, schedule, coming)
		if not payment:
			continue
		due_on = getdate(payment.due_date)
		progress = get_payment_progress(participant, schedule, on=due_on)
		body = [
			_("{0} is due for {1} on {2}. Your gifts are {3} short of all payments due by then.").format(
				escape_html(payment.label or _("A payment")),
				escape_html(trip.trip_name),
				frappe.utils.formatdate(due_on),
				fmt_money(progress["short"], currency=trip.currency),
			)
		]
		subject = _("Trip payment due soon: {0}").format(trip.trip_name)
		sent += _remind(participant, subject, body, "payment_reminded_for", due_on)
	return sent


def _next_uncovered(participant, schedule, coming):
	"""The first of the *coming* payments that *participant* is behind on and was not reminded of."""
	reminded = participant.payment_reminded_for
	for payment in coming:
		if reminded and getdate(payment.due_date) <= getdate(reminded):
			continue
		if get_payment_progress(participant, schedule, on=payment.due_date)["status"] == "Behind":
			return payment
	return None


def _feedback(trip, team, day) -> int:
	"""Ask each team member, once, how the trip went, after it ends."""
	end = getdate(trip.end_date or trip.start_date)
	if not end < day <= add_days(end, SETTINGS.feedback_within_days):
		return 0
	sent = 0
	for participant in team:
		if participant.feedback_requested_on:
			continue
		link = get_feedback_link(participant.name)
		body = [
			_("Thank you for going on {0}.").format(escape_html(trip.trip_name)),
			_("Tell us how it went, so the next team is better prepared:")
			+ f' <a href="{escape_html(link)}">{escape_html(link)}</a>',
		]
		subject = _("How was {0}?").format(trip.trip_name)
		sent += _remind(participant, subject, body, "feedback_requested_on", day)
	return sent


def _list(items) -> str:
	return "<ul>" + "".join(f"<li>{escape_html(item)}</li>" for item in items) + "</ul>"


def _remind(participant, subject: str, body: list[str], field: str, value) -> int:
	"""Email *participant*, and keep *value* in *field* of their record when it went out."""
	sent = _send(participant, subject, body)
	if sent:
		frappe.db.set_value(PARTICIPANT, participant.name, field, value, update_modified=False)
	return sent


def _send(participant, subject: str, body: list[str]) -> int:
	"""Email *participant*; 1 when it went out, 0 when it failed and was logged."""
	try:
		frappe.sendmail(
			recipients=[participant.email],
			subject=subject,
			message="".join(f'<div style="margin-bottom: 1em">{part}</div>' for part in body),
			reference_doctype=PARTICIPANT,
			reference_name=participant.name,
		)
	except Exception:
		frappe.log_error(title=_("Trip reminder not sent"), reference_doctype=PARTICIPANT)
		return 0
	return 1
