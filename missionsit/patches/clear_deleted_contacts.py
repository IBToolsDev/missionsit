# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Take deleted contacts out of households and gifts in kind.

A household or a gift that named a deleted contact could not be saved. The gift keeps the giver's name. Members
of a household also get their contact's name as it is now.
"""

import frappe

from missionsit.mit_contacts.all_contacts import ALL, GIFT, MEMBER


def execute():
	contacts = dict(frappe.get_all(ALL, fields=["name", "contact_name"], as_list=True))
	for row in frappe.get_all(MEMBER, fields=["name", "member", "member_name"]):
		if row.member not in contacts:
			frappe.db.delete(MEMBER, {"name": row.name})
		elif row.member_name != contacts[row.member]:
			frappe.db.set_value(MEMBER, row.name, "member_name", contacts[row.member], update_modified=False)
	for gift in frappe.get_all(GIFT, filters={"giver": ["is", "set"]}, fields=["name", "giver"]):
		if gift.giver not in contacts:
			frappe.db.set_value(GIFT, gift.name, "giver", None, update_modified=False)
