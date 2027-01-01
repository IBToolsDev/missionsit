# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Correspondence Settings: how long letters, thank yous and campaigns have, and what the Correspondence home warns about.

Each field starts at the number the app used before it had this page."""

from frappe.model.document import Document


class MitConfigsCorrespondenceSettings(Document):
	"""The Correspondence module's settings."""
