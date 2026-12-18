# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Trip Incident: something that went wrong on a trip, such as an injury, an illness or a lost passport, and
what was done about it.

An incident of High or Critical severity emails the trip's missionary as soon as it is recorded, or as soon
as it is raised to High or Critical. Incidents not yet closed show on the Trips home. Its missionary comes
from the trip, so a missionary reads only the incidents of their own trips.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import escape_html

from missionsit.mit_trips.doctype.mit_trips_update.mit_trips_update import check_on_trip, check_trip_in_reach

URGENT = ("High", "Critical")


class MitTripsIncident(Document):
	"""Something that went wrong on a trip, and what was done about it."""

	def validate(self):
		check_trip_in_reach(self.trip)
		check_on_trip([self.participant], self.trip)
		if self.status == "Closed" and not self.resolution_date:
			self.resolution_date = frappe.utils.today()

	def on_update(self):
		before = self.get_doc_before_save()
		if self.severity in URGENT and (not before or before.severity not in URGENT):
			self.tell_missionary()

	def tell_missionary(self) -> None:
		"""Email the trip's missionary that this incident happened."""
		email = get_missionary_email(self.missionary)
		if not email:
			return
		trip_name = frappe.db.get_value("Mit Trips", self.trip, "trip_name") or self.trip
		try:
			frappe.sendmail(
				recipients=[email],
				subject=_("{0} incident on {1}: {2}").format(
					_(self.severity), trip_name, _(self.incident_type)
				),
				message=f"<p>{escape_html(self.description)}</p>"
				+ (
					f"<p><b>{escape_html(_('What was done:'))}</b> {escape_html(self.action_taken)}</p>"
					if self.action_taken
					else ""
				),
				reference_doctype=self.doctype,
				reference_name=self.name,
			)
		except Exception:
			frappe.log_error(title=_("Incident email not sent"), reference_doctype=self.doctype)
			frappe.msgprint(_("The missionary could not be emailed about this incident."), indicator="orange")


def get_missionary_email(missionary: str | None) -> str | None:
	"""Where to email *missionary*: their user's address, or the email on their profile."""
	if not missionary:
		return None
	user, email = frappe.db.get_value("Mit Directory Missionaries", missionary, ["user", "email"]) or (
		None,
		None,
	)
	return (frappe.db.get_value("User", user, "email") if user else None) or email
