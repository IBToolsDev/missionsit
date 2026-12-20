# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Stewardship Settings: what the Stewardship home warns about, and whether recurring gifts move on by themselves.

Each field starts at the number the app used before it had this page."""

from frappe.model.document import Document


class MitConfigsStewardshipSettings(Document):
	"""The Stewardship module's settings."""
