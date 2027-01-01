# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Directory Settings: when church information counts as up to date, and how many churches one web app submission can send.

Each field starts at the number the app used before it had this page."""

from frappe.model.document import Document


class MitConfigsDirectorySettings(Document):
	"""The Directory module's settings."""
