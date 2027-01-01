# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Partner: a church, missionary, organization or supporter who works on an outreach project.

It takes its missionary from the project, and its name from the record it links to.
"""

import frappe
from frappe import _

from missionsit.missionary_scope import check_contact_in_reach
from missionsit.mit_outreach.outreach_record import OutreachRecord

# Partner type: the link field that names the partner, and the doctype it links to.
PARTNER_LINKS = {
	"Church": ("church", "Mit Directory Church"),
	"Missionary": ("partner_missionary", "Mit Directory Missionaries"),
	"Organization": ("organization", "Mit Directory Organizations"),
	"Supporter": ("supporter", "Mit Contacts Supporter"),
}


class MitOutreachPartner(OutreachRecord):
	"""A church, missionary, organization or supporter who works on an outreach project."""

	parent_link = "project"
	date_range = ("start_date", "end_date")

	def before_validate(self):
		super().before_validate()
		chosen = PARTNER_LINKS.get(self.partner_type)
		for fieldname, _doctype in PARTNER_LINKS.values():
			if not chosen or fieldname != chosen[0]:
				self.set(fieldname, None)
		self.partner_name = get_partner_name(self.partner_type, chosen and self.get(chosen[0]))

	def validate(self):
		super().validate()
		check_contact_in_reach(self.missionary, self.supporter)
		if self.partner_type and not self.partner_name:
			frappe.throw(
				_("Fill in {0} to name this partner.").format(_(self.partner_type)), frappe.MandatoryError
			)


def get_partner_name(partner_type: str | None, partner: str | None) -> str | None:
	"""The display name of *partner*, the record a partner of *partner_type* links to."""
	if not partner:
		return None
	doctype = PARTNER_LINKS[partner_type][1]
	title_field = frappe.get_meta(doctype).get_title_field()
	return frappe.db.get_value(doctype, partner, title_field) or partner
