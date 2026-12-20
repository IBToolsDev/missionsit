# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Prayer Wall Settings: how long answered prayer is shown, when a request counts as long in prayer, and the daily reminders.

Each field starts at the number the app used before it had this page."""

from frappe.model.document import Document


class MitConfigsPrayerWallSettings(Document):
	"""The Prayer Wall module's settings."""
