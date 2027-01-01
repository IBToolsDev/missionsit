# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Contacts Settings: what the Contacts home counts as new and looks ahead to.

Each field starts at the number the app used before it had this page."""

from frappe.model.document import Document


class MitConfigsContactsSettings(Document):
	"""The Contacts module's settings."""
