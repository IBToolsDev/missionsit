# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Household: contacts who live together, from any contact list, so one letter or card reaches them all."""

import frappe
from frappe import _
from frappe.model.document import Document

HOUSEHOLD = "Mit Contacts Household"
ALL = "Mit Contacts All"
MEMBER = "Mit Contacts Household Member"


class MitContactsHousehold(Document):
	"""Contacts who live together, with the greeting and mailing address one letter to them uses."""

	def validate(self):
		seen = set()
		for row in self.members:
			if row.member in seen:
				frappe.throw(_("{0} is listed twice.").format(row.member_name or row.member))
			seen.add(row.member)
			if frappe.db.get_value(ALL, row.member, "missionary") != self.missionary:
				frappe.throw(
					_("{0} is not a contact of this missionary.").format(row.member_name or row.member)
				)
			other = frappe.db.get_value(
				MEMBER,
				{"member": row.member, "parenttype": self.doctype, "parent": ["!=", self.name]},
				"parent",
			)
			if other:
				frappe.throw(
					_("{0} already lives in household {1}.").format(row.member_name or row.member, other)
				)


def get_mailing_households(contact_doctype: str, contacts: list[str], missionary: str) -> dict[str, dict]:
	"""The household of each of *contacts* who lives in one with a mailing address. Mail goes to that
	address, one piece for all who live there."""
	if not contacts:
		return {}
	household, member, everyone = (frappe.qb.DocType(name) for name in (HOUSEHOLD, MEMBER, ALL))
	rows = (
		frappe.qb.from_(member)
		.join(everyone)
		.on(everyone.name == member.member)
		.join(household)
		.on((household.name == member.parent) & (member.parenttype == HOUSEHOLD))
		.select(
			everyone.contact,
			household.name,
			household.household_name,
			household.mailing_address,
			household.country,
		)
		.where((everyone.contact_doctype == contact_doctype) & everyone.contact.isin(contacts))
		.where((household.missionary == missionary) & (household.mailing_address != ""))
	).run(as_dict=True)
	return {row.contact: row for row in rows}
