# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Fill each supporter's Referred By from the old Supporter Referral records.

Supporter Referral was a doctype of its own. Migrate removes it now that Referred By is a field on the
Supporter, but its table stays. Copy the earliest referral of each supporter whose referrer belongs to the
same missionary. The referral's date, status and notes are not kept. This runs before
`name_contacts_by_series`, which renames supporters and updates Referred By with them.
"""

import frappe

SUPPORTER = "Mit Contacts Supporter"
REFERRAL = "Mit Contacts Supporter Referral"


def execute():
	if f"tab{REFERRAL}" not in frappe.db.get_tables(cached=False):
		return
	if not {"supporter", "referred_by"} <= set(frappe.db.get_table_columns(REFERRAL)):
		return
	referrals = frappe.db.sql(
		f"select `supporter`, `referred_by` from `tab{REFERRAL}` "
		"order by `referral_date` is null, `referral_date`, `creation`",
		as_dict=True,
	)
	missionary_of = dict(frappe.get_all(SUPPORTER, fields=["name", "missionary"], as_list=True))
	filled = set()
	for referral in referrals:
		supporter, referrer = referral.supporter, referral.referred_by
		if supporter in filled or supporter not in missionary_of or supporter == referrer:
			continue
		if missionary_of.get(referrer) != missionary_of[supporter]:
			continue
		if frappe.db.get_value(SUPPORTER, supporter, "referred_by"):
			continue
		frappe.db.set_value(SUPPORTER, supporter, "referred_by", referrer, update_modified=False)
		filled.add(supporter)
	frappe.db.commit()
