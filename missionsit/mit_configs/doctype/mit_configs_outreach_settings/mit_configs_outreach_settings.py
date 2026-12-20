# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Outreach Settings: when a project or a decision shows on the Outreach home.

Each field starts at the number the app used before it had this page."""

from frappe.model.document import Document


class MitConfigsOutreachSettings(Document):
	"""The Outreach module's settings."""
