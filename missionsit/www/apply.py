# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Context for /apply/<trip>: resolves a Trip and offers a public application form."""

import frappe
from frappe.rate_limiter import rate_limit

from missionsit.mit_trips.doctype.mit_trips.mit_trips import takes_applications
from missionsit.mit_web_app.doctype.mit_web_app_blocked_sender.mit_web_app_blocked_sender import is_blocked

no_cache = 1

TRIP_FIELDS = [
	"name",
	"trip_name",
	"status",
	"visibility",
	"destination_country",
	"destination",
	"start_date",
	"end_date",
	"description",
]


def get_context(context):
	trip_name = frappe.form_dict.get("trip") or (
		frappe.request.path.split("/apply/", 1)[-1] if frappe.request else ""
	)
	if not trip_name:
		frappe.local.flags.redirect_location = "/"
		raise frappe.Redirect
	context.no_cache = 1
	# A closed page names no trip, so it says nothing about one that is Private.
	context.trip = get_open_trip(trip_name)
	context.title = context.trip.trip_name if context.trip else frappe._("Applications are closed")
	return context


def get_open_trip(name: str) -> dict | None:
	"""The trip *name* when it takes applications now, or None."""
	trip = frappe.db.get_value("Mit Trips", name, TRIP_FIELDS, as_dict=True)
	return trip if trip and takes_applications(trip) else None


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
	"""Insert a Trip Application from a public form. Returns *{name}*."""
	if not get_open_trip(trip):
		frappe.throw(frappe._("This trip does not take applications now."))
	if is_blocked(email):
		return {"name": ""}
	application = frappe.get_doc(
		{
			"doctype": "Mit Trips Application",
			"trip": trip,
			"applicant_name": applicant_name,
			"email": email,
			"phone": phone,
			"date_of_birth": date_of_birth or None,
			"motivation": motivation,
			"experience": experience,
			"emergency_contact": emergency_contact,
			"application_date": frappe.utils.today(),
			"status": "Submitted",
		}
	)
	application.insert(ignore_permissions=True)
	return {"name": application.name}
