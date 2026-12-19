# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Carry the saved Portal and Web Form Settings over to Web App Settings in Configs.

The two Singles merged into one. Frappe cannot rename a Single, so this copies their stored values in
tabSingles to the new name before the models sync, and migrate then drops the old DocTypes as orphans.
Web Form Settings' trip application and supporter signup switches repeated Portal's and are dropped. A
switch that was never stored is stored as on, the DocType's default, as a Single reads a missing value
as off.
"""

import frappe

SETTINGS = "Mit Configs Web App Settings"
# Old Single: {old field: new field}
MOVES = {
	"Mit Web App Portal": {
		"portal_title": "portal_title",
		"welcome_message": "welcome_message",
		"footer_text": "footer_text",
		"enable_signups": "enable_signups",
		"enable_donations": "enable_donations",
		"enable_trip_applications": "enable_trip_applications",
		"enable_prayer_requests": "enable_prayer_requests",
		"enable_marketplace_posts": "enable_marketplace_posts",
	},
	"Mit Web App Web Form Settings": {
		"notification_email": "notification_email",
		"enable_contact_form": "enable_contact_form",
		"success_message": "success_message",
	},
}
SWITCHES = (
	"enable_signups",
	"enable_donations",
	"enable_trip_applications",
	"enable_prayer_requests",
	"enable_marketplace_posts",
	"enable_contact_form",
	"enable_subscriptions",
)


def execute():
	stored = _stored(SETTINGS)
	moved = False
	for old, fields in MOVES.items():
		values = _stored(old)
		moved = moved or bool(values)
		for field, new in fields.items():
			if field in values and new not in stored:
				_store(new, values[field])
				stored[new] = values[field]
		frappe.db.delete("Singles", {"doctype": old})
	if moved:
		for field in SWITCHES:
			if field not in stored:
				_store(field, "1")
	frappe.clear_document_cache(SETTINGS, SETTINGS)


def _stored(doctype: str) -> dict:
	rows = frappe.db.sql("select field, value from `tabSingles` where doctype = %s", doctype)
	return dict(rows)


def _store(field: str, value) -> None:
	frappe.db.sql(
		"insert into `tabSingles` (doctype, field, value) values (%s, %s, %s)", (SETTINGS, field, value)
	)
