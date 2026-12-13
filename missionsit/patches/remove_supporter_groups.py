# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Keep each Email Campaign's audience when `Mit Contacts Supporter Group` goes away.

A Supporter Group held no members: a campaign sent to a group went to every supporter of the group's
missionary who gave email consent, and a campaign with no group sent to no one. A campaign now goes to
its own missionary's supporters in the same way. So this patch:

- fills the missionary of a campaign that names a group but no missionary, from the group, and
- sets a Scheduled campaign back to Draft when its audience would change: it had no group, or its group
  belonged to another missionary. It does not start sending on its own; someone schedules it again.

This runs under `pre_model_sync`, while the group table and the `supporter_group` column are still there.
Migrate then drops the DocType as an orphan, because its folder is gone, and leaves its table in place.
"""

import frappe

CAMPAIGN = "Mit Correspondence Email Campaign"
GROUP = "Mit Contacts Supporter Group"


def execute():
	if not frappe.db.table_exists(GROUP) or not frappe.db.has_column(CAMPAIGN, "supporter_group"):
		return
	campaign, group = frappe.qb.DocType(CAMPAIGN), frappe.qb.DocType(GROUP)
	rows = (
		frappe.qb.from_(campaign)
		.left_join(group)
		.on(group.name == campaign.supporter_group)
		.select(campaign.name, campaign.missionary, campaign.status, group.missionary.as_("group_missionary"))
		.where(campaign.status != "Sent")
	).run(as_dict=True)
	for row in rows:
		missionary = row.missionary or row.group_missionary
		if missionary != row.missionary:
			frappe.db.set_value(CAMPAIGN, row.name, "missionary", missionary, update_modified=False)
		if row.status == "Scheduled" and (not row.group_missionary or row.group_missionary != missionary):
			frappe.db.set_value(CAMPAIGN, row.name, "status", "Draft", update_modified=False)
