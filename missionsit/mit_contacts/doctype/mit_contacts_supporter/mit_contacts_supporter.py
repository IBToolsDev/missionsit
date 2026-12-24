# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Supporter: a person or family who partners with a missionary in prayer and giving."""

import frappe
from frappe import _
from frappe.model.document import Document

SUPPORTER = "Mit Contacts Supporter"
# The records that show their supporter's name as their title. Who reads a gift may not open its supporter.
TITLED_BY_SUPPORTER = (
	"Mit Stewardship Donation",
	"Mit Stewardship Pledge",
	"Mit Stewardship Recurring Donation",
)


class MitContactsSupporter(Document):
	"""A person or family who partners with a missionary in prayer and giving."""

	def validate(self):
		if self.email:
			frappe.utils.validate_email_address(self.email, throw=True)
		if self.spouse_email:
			frappe.utils.validate_email_address(self.spouse_email, throw=True)
		if self.consent_email and not self.consent_email_date:
			self.consent_email_date = frappe.utils.today()
		self._check_referred_by()

	def on_update(self):
		if not self.get_doc_before_save() or not self.has_value_changed("full_name"):
			return
		for doctype in TITLED_BY_SUPPORTER:
			frappe.db.set_value(
				doctype, {"supporter": self.name}, "supporter_name", self.full_name, update_modified=False
			)

	def _check_referred_by(self):
		"""Refuse the supporter as their own referrer, and a referrer of another missionary.

		A Missionary reads only their own supporters (missionsit.missionary_scope), so Referred By must
		not name a supporter of another missionary."""
		if not self.referred_by:
			return
		if self.referred_by == self.name:
			frappe.throw(_("A supporter cannot refer themselves."))
		if frappe.db.get_value(self.doctype, self.referred_by, "missionary") != self.missionary:
			frappe.throw(
				_("{0} {1} belongs to another missionary.").format(_(self.doctype), self.referred_by),
				frappe.PermissionError,
			)


def find_or_make_supporter(missionary: str, email: str, full_name: str) -> str:
	"""The supporter of *missionary* with this email, or a new one with the name that the person typed. When a
	couple shares one address, it is the one with that name."""
	full_name = full_name.strip()
	found = frappe.get_all(
		SUPPORTER,
		filters={"missionary": missionary, "email": email},
		fields=["name", "full_name"],
		order_by="creation asc",
	)
	for supporter in found:
		if supporter.full_name.casefold() == full_name.casefold():
			return supporter.name
	if found:
		return found[0].name

	first, _space, last = full_name.partition(" ")
	supporter = {
		"doctype": SUPPORTER,
		"missionary": missionary,
		"full_name": full_name,
		"first_name": first,
		"last_name": last,
		"email": email,
		"media_preference": "Email",
	}
	return frappe.get_doc(supporter).insert(ignore_permissions=True).name
