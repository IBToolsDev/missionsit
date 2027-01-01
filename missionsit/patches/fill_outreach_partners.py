# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Fill in the name and the missionary on outreach partners made before partners had them.

A partner's title was its project, so the Partners list showed the same project id on every row. A partner
now carries the name of the church, missionary, organization or supporter it links to. A Missionary read
outreach records through "Only If Creator"; they now read the records whose missionary is theirs
(missionsit.missionary_scope), so a partner takes its missionary from its project.
"""

import frappe

from missionsit.mit_outreach.doctype.mit_outreach_partner.mit_outreach_partner import (
	PARTNER_LINKS,
	get_partner_name,
)

PARTNER = "Mit Outreach Partner"
PROJECT = "Mit Outreach Project"


def execute():
	fields = ["name", "project", "partner_name", "missionary", "partner_type"]
	fields += [fieldname for fieldname, _doctype in PARTNER_LINKS.values()]
	for row in frappe.get_all(PARTNER, fields=fields):
		values = {}
		if not row.partner_name:
			link = PARTNER_LINKS.get(row.partner_type)
			values["partner_name"] = get_partner_name(row.partner_type, link and row.get(link[0]))
		if not row.missionary and row.project:
			values["missionary"] = frappe.db.get_value(PROJECT, row.project, "missionary")
		values = {field: value for field, value in values.items() if value}
		if values:
			frappe.db.set_value(PARTNER, row.name, values, update_modified=False)
