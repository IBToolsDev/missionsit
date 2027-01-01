# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Name the people who saw every record by their role, now that staff reach only the organizations that name them
and Trip Leaders only the trips that name them.

A Trip Leader leads the trips they added. Where the site has one organization, its Organization Admins, Member
Care workers and Trip Leaders are its staff. With more than one, an admin adds them by hand.
"""

import frappe
from frappe.utils.user import get_users_with_role

ORGANIZATION = "Mit Directory Organizations"
TRIP = "Mit Trips"
STAFF_ROLES = ("Organization Admin", "Member Care", "Trip Leader")


def execute():
	leaders = set(get_users_with_role("Trip Leader")) - {"Administrator"}
	for trip in frappe.get_all(TRIP, {"owner": ["in", sorted(leaders)]}, ["name", "owner"]):
		_add_row("Mit Trips Leader", TRIP, trip.name, "leaders", trip.owner)

	organizations = frappe.get_all(ORGANIZATION, fields=["name", "admin_user"], limit=2)
	if len(organizations) != 1:
		return
	organization = organizations[0]
	users = {user for role in STAFF_ROLES for user in get_users_with_role(role)}
	for user in sorted(users - {"Administrator", organization.admin_user}):
		_add_row("Mit Directory Organization Staff", ORGANIZATION, organization.name, "staff", user)


def _add_row(doctype: str, parenttype: str, parent: str, parentfield: str, user: str) -> None:
	"""Add *user* to the table of a record, without saving the record, which may not pass today's checks."""
	place = {"parenttype": parenttype, "parent": parent, "parentfield": parentfield}
	if frappe.db.exists(doctype, {**place, "user": user}):
		return
	row = frappe.get_doc(
		{"doctype": doctype, **place, "user": user, "idx": frappe.db.count(doctype, place) + 1}
	)
	if row.meta.has_field("full_name"):
		row.full_name = frappe.db.get_value("User", user, "full_name")
	row.db_insert()
