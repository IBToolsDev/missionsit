# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Web App Settings: what visitors can do on the web app at /missions, and how its forms answer.

The switches decide which forms the web app shows. The Web App home can flip them too. Member Signups is the
setting in Frappe's Website Settings that the sign-in page follows: it reads that one, and changes it only when
somebody flips the switch.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import cint

from missionsit.mit_stewardship.online_giving import get_stripe_accounts

WEBSITE = "Website Settings"


class MitConfigsWebAppSettings(Document):
	"""What visitors can do on the web app."""

	def load_from_db(self):
		super().load_from_db()
		self.enable_signups = int(is_signup_open())
		return self

	def onload(self):
		# The doctype is the payments app's, so a site may lack it and a Link to it would not do.
		self.set_onload("stripe_accounts", get_stripe_accounts())

	def validate(self):
		# The API can send it as text, and "0" is not empty.
		self.enable_signups = cint(self.enable_signups)
		if self.has_value_changed("stripe_account") and self.stripe_account:
			if self.stripe_account not in get_stripe_accounts():
				frappe.throw(_("There is no Stripe Settings record named {0}.").format(self.stripe_account))

	def on_update(self):
		if self.has_value_changed("enable_signups"):
			frappe.db.set_single_value(WEBSITE, "disable_signup", 0 if self.enable_signups else 1)


def is_signup_open() -> bool:
	"""Whether visitors can make an account on this site."""
	return not cint(frappe.get_cached_doc(WEBSITE).disable_signup)
