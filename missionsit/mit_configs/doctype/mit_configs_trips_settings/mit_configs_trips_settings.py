# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Trips Settings: when trip teams get their reminders, and what the Trips home looks ahead to.

Each field starts at the number the app used before it had this page."""

from frappe.model.document import Document


class MitConfigsTripsSettings(Document):
	"""The Trips module's settings."""
