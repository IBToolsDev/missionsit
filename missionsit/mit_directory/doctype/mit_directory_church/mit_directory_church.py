# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.core.doctype.user_permission.user_permission import get_user_permissions
from frappe.model.document import Document

from missionsit.countries import get_standard_name

# Tier 1 countries: a public church listing can put the church in danger. A church in one of them
# is always Private, however it was added. Names are spelled as in Frappe's Country list; a Country
# record with another spelling counts too (see is_restricted).
# Who looks after the churches that every organization shares.
DIRECTORY_ROLES = {"System Manager", "Organization Admin", "Directory Manager"}
RESTRICTED_COUNTRIES = frozenset(
	(
		"Afghanistan",
		"Algeria",
		"Azerbaijan",
		"Bahrain",
		"Bangladesh",
		"Bhutan",
		"Brunei Darussalam",
		"China",
		"Comoros",
		"Cuba",
		"Egypt",
		"Eritrea",
		"Iran",
		"Iraq",
		"Jordan",
		"Kazakhstan",
		"Korea, Democratic Peoples Republic of",
		"Kuwait",
		"Kyrgyzstan",
		"Lao Peoples Democratic Republic",
		"Libya",
		"Malaysia",
		"Maldives",
		"Mauritania",
		"Morocco",
		"Myanmar",
		"Nicaragua",
		"Oman",
		"Pakistan",
		"Qatar",
		"Russian Federation",
		"Saudi Arabia",
		"Somalia",
		"Sudan",
		"Syria",
		"Tajikistan",
		"Tunisia",
		"Turkmenistan",
		"Türkiye",
		"United Arab Emirates",
		"Uzbekistan",
		"Vietnam",
		"Yemen",
	)
)


class MitDirectoryChurch(Document):
	def validate(self):
		# Completeness flags are computed, never hand-maintained:
		# the directory shows at a glance which contact facts a
		# church record actually carries.
		self.has_phone = 1 if self.phone else 0
		self.has_email = 1 if self.email else 0
		self.has_website = 1 if self.website else 0
		self.has_location = 1 if self.location else 0
		self._make_restricted_private()
		self._keep_original_info_sources()
		self._stamp_info_changes()
		self._guard_shared_contributions()

	def _keep_original_info_sources(self):
		# The original directory list's details: set by the import, never changed by a save.
		if before := self.get_doc_before_save():
			self.info_sources = before.info_sources

	def _stamp_info_changes(self):
		# Set here, not trusted from the form, so an update or a note always names who really added it.
		before = self.get_doc_before_save()
		for table, date_field in (("info_changes", "added_on"), ("public_notes", "note_date")):
			saved = {row.name for row in (before.get(table) if before else [])}
			for row in self.get(table):
				if row.name not in saved:
					row.added_by = frappe.session.user
					row.set(date_field, frappe.utils.today())

	def _make_restricted_private(self):
		if self.visibility == "Private" or not is_restricted(self.country):
			return
		if not self.is_new() and not self.has_value_changed("country"):
			frappe.msgprint(
				_("A church in {0} is always Private, so it stays off the public directory.").format(
					_(self.country)
				),
				alert=True,
			)
		self.visibility = "Private"

	def _guard_shared_contributions(self):
		# Comments and accommodation listings on a profile are the
		# shared data missionaries gathered by their own labor.
		# Adding them is limited to admins, approved missionaries,
		# and a missionary's own churches. (Church and agency
		# accounts keep their own profile, and are not the
		# Missionary role, so they are not caught by this guard.)
		user = frappe.session.user
		if user == "Administrator" or "Missionary" not in frappe.get_roles(user):
			return
		if has_full_directory_access(user) or self.name in own_church_names(user):
			return
		before = self.get_doc_before_save()
		for table in ("public_notes", "accommodations"):
			old = {row.name for row in (getattr(before, table, None) or [])}
			if any(not row.name or row.name not in old for row in getattr(self, table, [])):
				frappe.throw(
					_("Only approved missionaries can add comments or accommodations to a church profile.")
				)


def is_restricted(country: str | None) -> bool:
	"""Whether a church in *country* is always Private. A Country record that the site named itself counts
	by its code too, as its name can be in any language."""
	if not country:
		return False
	code = frappe.db.get_value("Country", country, "code")
	return not RESTRICTED_COUNTRIES.isdisjoint((get_standard_name(country), get_standard_name(code)))


def _missionary_for(user):
	return frappe.db.get_value(
		"Mit Directory Missionaries",
		{"user": user},
		["name", "status", "support_model", "is_verified", "sending_church"],
		as_dict=True,
	)


def own_church_names(user):
	"""The churches a missionary may always see in full: his sending
	church, and the church(es) he has planted (Ministry Projects of
	type Church Plant that name a Church)."""
	missionary = _missionary_for(user)
	if not missionary:
		return set()
	names = set()
	if missionary.sending_church:
		names.add(missionary.sending_church)
	for project in frappe.get_all(
		"Mit Outreach Project",
		filters={"missionary": missionary.name, "project_type": "Church Plant"},
		fields=["church"],
	):
		if project.church:
			names.add(project.church)
	return names


def runs_directory(user: str | None = None) -> bool:
	"""Whether *user* looks after the churches that everybody shares: reviews what people send in, and opens
	every profile."""
	user = user or frappe.session.user
	return user == "Administrator" or not DIRECTORY_ROLES.isdisjoint(frappe.get_roles(user))


def has_full_directory_access(user):
	"""Full church profiles are for admins and for missionaries
	whose Directory Access Request an admin has approved. The
	shared data was collected by missionaries' hard labor, so it
	is not open by default: a missionary asks, and an admin
	grants it."""
	roles = frappe.get_roles(user)
	if runs_directory(user):
		return True
	if "Missionary" not in roles:
		return False
	missionary = _missionary_for(user)
	if not missionary:
		return False
	return bool(
		frappe.db.exists(
			"Mit Directory Access Request",
			{"missionary": missionary.name, "status": "Approved"},
		)
	)


def _user_permission_values(user: str, doctype: str) -> set[str]:
	"""The *doctype* records that User Permissions tie *user* to, for churches."""
	return {
		row.get("doc")
		for row in get_user_permissions(user).get(doctype, [])
		if row.get("applicable_for") in (None, "", "Mit Directory Church")
	}


def member_church_names(user: str) -> set[str]:
	"""The churches *user* belongs to: a missionary's own churches, the sending church of a tentmaker, and
	the churches that User Permissions name for the account."""
	names = own_church_names(user) | _user_permission_values(user, "Mit Directory Church")
	if "Tentmaker" in frappe.get_roles(user):
		names |= set(
			frappe.get_all("Mit Directory Tentmakers", filters={"user": user}, pluck="sending_church")
		)
	return names - {None, ""}


def is_member_of(user: str, church: str) -> bool:
	"""Whether *church* is one that *user* belongs to, by itself or through their organization."""
	if not church:
		return False
	if church in member_church_names(user):
		return True
	organization = frappe.db.get_value("Mit Directory Church", church, "organization")
	return bool(organization) and organization in _user_permission_values(user, "Mit Directory Organizations")


def check_church_in_reach(doc, fieldname: str) -> None:
	"""Refuse a church that the user cannot read, in a field that would let them read it. Otherwise a
	person could open any church by naming it as their own."""
	church = doc.get(fieldname)
	if not church or doc.flags.ignore_permissions:
		return
	if not frappe.has_permission("Mit Directory Church", "read", doc=church):
		frappe.throw(
			_("Ask an admin to set {0}. You can choose only a church you belong to.").format(
				_(doc.meta.get_label(fieldname))
			),
			frappe.PermissionError,
		)


def get_permission_query_conditions(user=None):
	"""Admins and approved missionaries list every church. Everyone else lists only the churches they
	belong to."""
	user = user or frappe.session.user
	if has_full_directory_access(user):
		return ""
	rules = [
		f"`tabMit Directory Church`.`{field}` in ({', '.join(frappe.db.escape(name) for name in sorted(names))})"
		for field, names in (
			("name", member_church_names(user)),
			("organization", _user_permission_values(user, "Mit Directory Organizations")),
		)
		if names
	]
	return f"({' or '.join(rules)})" if rules else "1=0"


def has_permission(doc, ptype=None, user=None):
	"""The same rules as the list. The roles still decide who may change a church. An account that serves
	an organization may add a church to it."""
	user = user or frappe.session.user
	if has_full_directory_access(user) or is_member_of(user, doc.name):
		return True
	return doc.is_new() and doc.get("organization") in _user_permission_values(
		user, "Mit Directory Organizations"
	)
