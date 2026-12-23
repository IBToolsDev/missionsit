# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Context for /apply/<trip>: resolves a Trip and offers a public application form."""

import frappe
from frappe.rate_limiter import rate_limit
from frappe.utils import escape_html

from missionsit.mit_trips.doctype.mit_trips.mit_trips import takes_applications
from missionsit.mit_web_app.doctype.mit_web_app_blocked_sender.mit_web_app_blocked_sender import is_blocked

no_cache = 1


def get_context(context):
	trip_name = frappe.form_dict.get("trip") or (frappe.request.path.split("/apply/", 1)[-1] if frappe.request else "")
	if not trip_name:
		frappe.local.flags.redirect_location = "/"
		raise frappe.Redirect
	trip = frappe.db.get_value(
		"Mit Trips",
		trip_name,
		["name", "trip_name", "status", "destination", "start_date", "end_date", "description"],
		as_dict=True,
	)
	context.no_cache = 1
	# A closed page names no trip, so it says nothing about one that was never open to the public.
	context.trip = trip if trip and takes_applications(trip.status, trip.start_date) else None
	context.title = context.trip.trip_name if context.trip else frappe._("Applications are closed")
	return context


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)  # A whole church may apply from one network.
def submit_application(
	trip: str,
	applicant_name: str,
	email: str,
	phone: str = "",
	date_of_birth: str = "",
	motivation: str = "",
	experience: str = "",
	emergency_contact: str = "",
) -> dict:
	"""Insert a Trip Application from a public form. Returns *{name}*. A blocked sender's application is
	dropped, and the form thanks them as it thanks everyone."""
	found = frappe.db.get_value("Mit Trips", trip, ["status", "start_date"], as_dict=True)
	if not found or not takes_applications(found.status, found.start_date):
		frappe.throw(frappe._("Trip {0} is not accepting applications.").format(trip))
	if is_blocked(email):
		return {"received": 0}
	application = frappe.get_doc(
		{
			"doctype": "Mit Trips Application",
			"trip": trip,
			"applicant_name": applicant_name,
			"email": email,
			"phone": phone,
			"date_of_birth": date_of_birth or None,
			"motivation": _as_paragraphs(motivation),
			"experience": _as_paragraphs(experience),
			"emergency_contact": emergency_contact,
			"application_date": frappe.utils.today(),
			"status": "Submitted",
		}
	)
	application.insert(ignore_permissions=True)
	return {"name": application.name}


def _as_paragraphs(text: str) -> str:
	"""The plain *text* an applicant typed, escaped, as a Text Editor field keeps it: a paragraph a line."""
	return "".join(f"<p>{escape_html(line) or '<br>'}</p>" for line in (text or "").strip().splitlines())
