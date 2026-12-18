# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Trip Feedback: what one team member said about a trip after it ended.

After a trip ends, each team member gets an email with their own link to /trip-feedback/<key> (see
send_reminders in mit_trips.py). The page needs no sign in: the key, kept on the participant, says who is
answering. Each team member answers once. Their missionary comes from the trip, so a missionary reads only
the feedback on their own trips, and no one changes a response in the desk.
"""

import frappe
from frappe.model.document import Document

PARTICIPANT = "Mit Trips Participant"
RATINGS = ("overall_rating", "preparation_rating", "leadership_rating", "host_rating")


class MitTripsFeedback(Document):
	"""What one team member said about a trip after it ended."""


def get_feedback_link(participant: str) -> str:
	"""The link where *participant* gives feedback on their trip. Makes their key the first time."""
	key = frappe.db.get_value(PARTICIPANT, participant, "feedback_key")
	if not key:
		key = frappe.generate_hash(length=24)
		frappe.db.set_value(PARTICIPANT, participant, "feedback_key", key, update_modified=False)
	return frappe.utils.get_url(f"/trip-feedback/{key}")


def get_participant_for_key(key: str | None):
	"""The participant whose feedback *key* this is, with their trip, or None."""
	if not key or len(key) < 16:
		return None
	return frappe.db.get_value(
		PARTICIPANT, {"feedback_key": key}, ["name", "trip", "full_name"], as_dict=True
	)


def save_feedback(participant, answers: dict) -> str:
	"""Store *participant*'s *answers*: ratings 1 to 5, would go again, and their words. Returns its name."""
	if frappe.db.exists("Mit Trips Feedback", {"participant": participant.name}):
		frappe.throw(frappe._("Thank you. Your feedback on this trip is already in."))
	doc = frappe.new_doc("Mit Trips Feedback")
	doc.update(
		{
			"trip": participant.trip,
			"participant": participant.name,
			"submitted_on": frappe.utils.today(),
			"would_go_again": answers.get("would_go_again")
			if answers.get("would_go_again") in ("Yes", "Maybe", "No")
			else None,
			**{
				field: (answers.get(field) or "")[:2000]
				for field in ("highlights", "improvements", "comments")
			},
		}
	)
	for field in RATINGS:
		stars = frappe.utils.cint(answers.get(field))
		# A Rating field keeps a fraction of full marks.
		doc.set(field, min(max(stars, 0), 5) / 5)
	# The key on the link proves who is answering; a guest has no permission of their own.
	doc.insert(ignore_permissions=True)
	return doc.name
