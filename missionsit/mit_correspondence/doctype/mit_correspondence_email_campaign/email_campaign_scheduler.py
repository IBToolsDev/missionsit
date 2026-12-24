# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Hourly scheduler for Email Campaigns whose scheduled_date has arrived."""

import frappe
from frappe import _
from frappe.utils import now, sanitize_html

from missionsit.mit_configs.settings import ModuleSettings

SETTINGS = ModuleSettings("Mit Configs Correspondence Settings")
CAMPAIGN = "Mit Correspondence Email Campaign"


def send_due_campaigns():
	"""Send every Scheduled campaign whose scheduled_date has passed, unless the Correspondence settings
	hold them all. One that fails sends nothing, stays Scheduled, and is tried again in the next hour."""
	if not SETTINGS.send_campaigns:
		return
	due = frappe.get_all(
		CAMPAIGN, filters={"status": "Scheduled", "scheduled_date": ["<=", now()]}, pluck="name"
	)
	for name in due:
		campaign = frappe.get_doc(CAMPAIGN, name)
		frappe.db.savepoint("campaign")
		try:
			campaign.send_now()
		except Exception as error:
			frappe.db.rollback(save_point="campaign")
			tell_why_not_sent(campaign, error)


def tell_why_not_sent(campaign, error: Exception) -> None:
	"""Write the reason on *campaign*, once until it is saved again: the next hours fail the same way."""
	if isinstance(error, frappe.ValidationError):
		reason = str(error)
	else:
		reason = _("There was an error on the site. Ask an admin to look in the Error Log.")
	# Clean, as a comment stores it: other quotes or an "&" would hide the comment of the hour before.
	text = sanitize_html(_("This campaign was not sent. {0}").format(reason), always_sanitize=True)
	told = {"reference_doctype": CAMPAIGN, "reference_name": campaign.name, "content": text}
	if frappe.db.exists("Comment", {**told, "creation": [">=", campaign.modified]}):
		return
	campaign.add_comment("Comment", text)
	frappe.log_error(f"Email Campaign {campaign.name} failed", frappe.get_traceback())
