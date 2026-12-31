# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Web App Settings: what visitors can do on the web app at /missions, and how its forms answer.

The switches decide which forms the web app shows. The Web App home can flip them too.

Member Signups is the site's own switch, Disable signups in Website Settings, seen from here: a change to either
one changes both, so this one always says what visitors can do.
"""

import frappe
from frappe.model.document import Document
from frappe.utils import cint
from frappe.website.utils import clear_website_cache

SETTINGS = "Mit Configs Web App Settings"
WEBSITE = "Website Settings"


class MitConfigsWebAppSettings(Document):
	"""What visitors can do on the web app."""

	def on_update(self):
		is_disabled = 0 if self.enable_signups else 1
		if cint(frappe.db.get_single_value(WEBSITE, "disable_signup")) != is_disabled:
			frappe.db.set_single_value(WEBSITE, "disable_signup", is_disabled)
			frappe.clear_document_cache(WEBSITE, WEBSITE)
			clear_website_cache()


def read_signups(doc=None, method=None) -> None:
	"""Website Settings on_update, after install and a patch: set Member Signups to what the site allows."""
	is_enabled = 0 if frappe.db.get_single_value(WEBSITE, "disable_signup") else 1
	settings = frappe.get_doc(SETTINGS)
	if cint(settings.enable_signups) != is_enabled:
		settings.enable_signups = is_enabled
		# Whoever may change Website Settings has already changed it.
		settings.save(ignore_permissions=True)
