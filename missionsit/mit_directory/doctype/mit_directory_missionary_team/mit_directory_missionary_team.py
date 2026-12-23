# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Missionary Team: missionaries who serve together on one field, with a leader and members.

System Managers manage every team. An Organization Admin manages the teams of the organizations they
administer. A Missionary reads only the teams they lead or belong to, and a team's leader also changes its
members. A leader adds only missionaries of the team's organization, and cannot hand the team to another
leader or organization.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, today

from missionsit.missionary_scope import (
	admin_organizations,
	is_new,
	is_organization_admin,
	missionaries_for,
	missionary_for,
	reach_conditions,
)

TEAM = "Mit Directory Missionary Team"
MEMBER = "Mit Directory Missionary Team Member"
MISSIONARY = "Mit Directory Missionaries"
# What a member may do with their team. The leader may also change it.
MEMBER_PTYPES = {None, "read", "select", "print", "email", "report", "export"}


class MitDirectoryMissionaryTeam(Document):
	"""Missionaries who serve together."""

	def validate(self):
		self._keep_to_own_organization()
		self._keep_leader_to_members()
		self._add_leader_to_members()
		self._keep_new_members_in_reach()
		self._check_members()
		self._fill_member_names()
		self.member_count = sum(1 for row in self.members if _is_active(row))

	def _keep_to_own_organization(self):
		"""An Organization Admin keeps a team under one of their own organizations."""
		organizations = admin_organizations(frappe.session.user)
		if organizations is not None and self.organization not in organizations:
			frappe.throw(_("Choose one of your own organizations for this team."), frappe.PermissionError)

	def _keep_leader_to_members(self):
		"""A leader who is a Missionary changes the members, not who leads the team or where it belongs."""
		missionary = missionary_for(frappe.session.user)
		before = self.get_doc_before_save()
		if missionary is None or not before:
			return
		if self.leader != before.leader or self.organization != before.organization:
			frappe.throw(
				_("Only an admin can change the team's leader or organization."), frappe.PermissionError
			)

	def _keep_new_members_in_reach(self):
		"""A leader adds only missionaries of the team's organization, and an Organization Admin only
		missionaries of their own organizations. Saving reads each member's name, so a member out of reach
		would show a missionary the user may not see."""
		user = frappe.session.user
		if missionary_for(user) is not None:
			allowed = set(get_organization_missionaries(self.organization))
		else:
			allowed = missionaries_for(user)
			if allowed is None:
				return
		before = self.get_doc_before_save()
		known = {row.missionary for row in before.members} if before else set()
		for row in self.members:
			if row.missionary not in known and row.missionary not in allowed:
				frappe.throw(
					_("Row {0}: add only missionaries of the team's organization.").format(row.idx),
					frappe.PermissionError,
				)

	def _fill_member_names(self):
		"""Each member's name, read here so a leader need not read the members' own records."""
		names = dict(
			frappe.get_all(
				MISSIONARY,
				filters={"name": ["in", [row.missionary for row in self.members]]},
				fields=["name", "missionary_name"],
				as_list=True,
			)
		)
		for row in self.members:
			row.missionary_name = names.get(row.missionary)

	def _add_leader_to_members(self):
		"""The leader is always on the team, with the Leader role."""
		if not self.leader:
			return
		row = next((row for row in self.members if row.missionary == self.leader), None)
		if row:
			row.role = "Leader"
		else:
			self.append("members", {"missionary": self.leader, "role": "Leader", "joined_on": self.formed_on})

	def _check_members(self):
		"""Each missionary is on the team once, and leaves after they join."""
		seen = set()
		for row in self.members:
			if row.missionary in seen:
				frappe.throw(_("Row {0}: {1} is already on this team.").format(row.idx, row.missionary_name))
			seen.add(row.missionary)
			if row.joined_on and row.left_on and getdate(row.left_on) < getdate(row.joined_on):
				frappe.throw(_("Row {0}: Left On must be after Joined On.").format(row.idx))


def _is_active(row) -> bool:
	"""Whether the member in *row* has not left the team yet."""
	return not row.left_on or getdate(row.left_on) > getdate(today())


def get_organization_missionaries(organization: str | None) -> list[str]:
	"""The missionaries whose record names *organization*."""
	if not organization:
		return []
	return frappe.get_all(MISSIONARY, filters={"organization": organization}, pluck="name")


@frappe.whitelist(methods=["GET"])
@frappe.validate_and_sanitize_search_inputs
def search_team_members(
	doctype: str, txt: str, searchfield: str, start: int, page_len: int, filters: dict
) -> list[tuple]:
	"""Missionaries to add to the team in *filters*: any the reader may see, or, for the team's leader,
	the missionaries of the team's organization."""
	team = frappe.db.get_value(TEAM, filters.get("team") or "", ["leader", "organization"], as_dict=True)
	missionary = missionary_for(frappe.session.user)
	conditions = {"missionary_name": ["like", f"%{txt}%"]}
	if missionary is None:
		return frappe.get_list(
			MISSIONARY,
			filters=conditions,
			fields=["name", "missionary_name"],
			limit_start=start,
			limit_page_length=page_len,
			as_list=True,
		)
	if not team or team.leader != missionary or not team.organization:
		return []
	return frappe.get_all(
		MISSIONARY,
		filters={**conditions, "organization": team.organization},
		fields=["name", "missionary_name"],
		limit_start=start,
		limit_page_length=page_len,
		as_list=True,
	)


def _get_reach(user: str) -> tuple[list[str], str | None] | None:
	"""The organizations *user* administers and their own Missionary record; None when nothing limits them."""
	organizations = admin_organizations(user)
	if organizations is None and missionary_for(user) is None:
		return None
	return organizations or [], frappe.db.get_value(MISSIONARY, {"user": user}, "name")


def get_permission_query_conditions(user: str | None = None) -> str:
	"""permission_query_conditions: an Organization Admin's teams, and the teams a missionary is on."""
	reach = _get_reach(user or frappe.session.user)
	if reach is None:
		return ""
	organizations, missionary = reach
	rules = [reach_conditions(f"`tab{TEAM}`.`organization`", organizations)]
	if missionary:
		own = frappe.db.escape(missionary)
		rules.append(
			f"`tab{TEAM}`.`leader` = {own} or `tab{TEAM}`.`name` in "
			f"(select `parent` from `tab{MEMBER}` where `parenttype` = '{TEAM}' and `missionary` = {own})"
		)
	return f"({' or '.join(rules)})"


def has_permission(doc, ptype=None, user=None) -> bool:
	"""has_permission: an Organization Admin's teams, and the teams a missionary leads or is on."""
	user = user or frappe.session.user
	reach = _get_reach(user)
	if reach is None:
		return True
	organizations, missionary = reach
	if doc.get("organization") in organizations:
		return True
	if is_organization_admin(user) and is_new(doc, ptype) and not doc.get("organization"):
		return True
	if not missionary:
		return False
	if ptype not in MEMBER_PTYPES:
		return doc.get("leader") == missionary
	return doc.get("leader") == missionary or any(
		row.missionary == missionary for row in doc.get("members") or []
	)
