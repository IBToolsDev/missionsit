# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Hourly scheduler for Email Campaigns whose scheduled_date has arrived.

A campaign that fails emails nobody, keeps the reason in Not Sent Because, and is tried again the next hour. The
Correspondence home lists it until it goes out.
"""

import frappe
from frappe.utils import now, strip_html

from missionsit.mit_configs.settings import ModuleSettings

CAMPAIGN = "Mit Correspondence Email Campaign"
SETTINGS = ModuleSettings("Mit Configs Correspondence Settings")


def send_due_campaigns():
	"""Send every Scheduled campaign whose scheduled_date has passed, unless the Correspondence settings
	hold them all."""
	if not SETTINGS.send_campaigns:
		return
	due = frappe.get_all(
		CAMPAIGN,
		filters={"status": "Scheduled", "scheduled_date": ["<=", now()]},
		pluck="name",
	)
	for name in due:
		frappe.db.savepoint("campaign")
		try:
			frappe.get_doc(CAMPAIGN, name).send_now()
		except Exception as error:
			trace = frappe.get_traceback()
			# Nothing of it goes out, so the next try does not email anybody twice.
			frappe.db.rollback(save_point="campaign")
			frappe.clear_last_message()
			_keep_error(name, strip_html(str(error)).strip() or type(error).__name__, trace)


def _keep_error(name: str, reason: str, trace: str) -> None:
	"""Store why the campaign *name* did not go out, and log it once for each new reason."""
	if frappe.db.get_value(CAMPAIGN, name, "send_error") == reason:
		return
	frappe.db.set_value(CAMPAIGN, name, "send_error", reason, update_modified=False)
	frappe.log_error(f"Email Campaign {name} failed", trace, CAMPAIGN, name)
