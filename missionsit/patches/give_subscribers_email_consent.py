# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Give Email Consent to the supporters whose signup for updates is confirmed.

Campaigns go only to supporters with Email Consent, and a confirmed subscription did not set it. A supporter
with a consent date and no consent took it back, so they stay without it.
"""

import frappe

SUPPORTER = "Mit Contacts Supporter"


def execute():
	confirmed = frappe.get_all(
		"Mit Web App Subscription",
		filters={"status": "Confirmed", "supporter": ["is", "set"]},
		fields=["supporter", "confirmed_on"],
	)
	asked = set(
		frappe.get_all(
			SUPPORTER,
			filters={
				"name": ["in", [row.supporter for row in confirmed]],
				"consent_email": 0,
				"consent_email_date": ["is", "not set"],
			},
			pluck="name",
		)
	)
	for row in confirmed:
		if row.supporter in asked:
			consent = {"consent_email": 1, "consent_email_date": frappe.utils.getdate(row.confirmed_on)}
			frappe.db.set_value(SUPPORTER, row.supporter, consent, update_modified=False)
