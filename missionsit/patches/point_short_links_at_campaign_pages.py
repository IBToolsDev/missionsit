# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Show on each short link to a campaign that it opens the campaign's own page. A visitor goes there already,
because the address is worked out at each click.
"""

import frappe

SHORT_LINK = "Mit Web App Short Link"


def execute():
	for name in frappe.get_all(SHORT_LINK, filters={"link_to": "Campaign"}, pluck="name"):
		link = frappe.get_doc(SHORT_LINK, name)
		link.db_set("target", link.get_target(), update_modified=False)
