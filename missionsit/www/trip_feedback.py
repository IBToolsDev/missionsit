# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Context for /trip-feedback/<key>: a team member's feedback form for a trip that has ended.

The key in the link is the participant's own (see mit_trips_feedback.py), so the page needs no sign in.
"""

import frappe
from frappe.rate_limiter import rate_limit

from missionsit.mit_trips.doctype.mit_trips_feedback.mit_trips_feedback import (
	get_participant_for_key,
	save_feedback,
)

no_cache = 1


def get_context(context):
	key = frappe.form_dict.get("key") or (
		frappe.request.path.split("/trip-feedback/", 1)[-1] if frappe.request else ""
	)
	participant = get_participant_for_key(key)
	if not participant:
		raise frappe.DoesNotExistError(frappe._("This feedback link is not valid."))
	context.no_cache = 1
	context.key = key
	context.participant = participant
	context.trip = frappe.db.get_value(
		"Mit Trips", participant.trip, ["trip_name", "destination", "start_date", "end_date"], as_dict=True
	)
	context.answered = bool(frappe.db.exists("Mit Trips Feedback", {"participant": participant.name}))
	context.title = frappe._("Feedback: {0}").format(context.trip.trip_name)
	return context


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=60 * 60)
def submit_feedback(
	key: str,
	would_go_again: str = "",
	overall_rating: int = 0,
	preparation_rating: int = 0,
	leadership_rating: int = 0,
	host_rating: int = 0,
	highlights: str = "",
	improvements: str = "",
	comments: str = "",
) -> dict:
	"""Store the feedback of the team member whose *key* this is. Returns *{name}*."""
	participant = get_participant_for_key(key)
	if not participant:
		frappe.throw(frappe._("This feedback link is not valid."), frappe.PermissionError)
	name = save_feedback(
		participant,
		{
			"would_go_again": would_go_again,
			"overall_rating": overall_rating,
			"preparation_rating": preparation_rating,
			"leadership_rating": leadership_rating,
			"host_rating": host_rating,
			"highlights": highlights,
			"improvements": improvements,
			"comments": comments,
		},
	)
	return {"name": name}
