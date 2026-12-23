# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document

# Tier 1 countries: a public church listing can put the church in danger. A church in one of them
# is always Private, however it was added. Names are spelled as in Frappe's Country list.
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
		if self.country not in RESTRICTED_COUNTRIES or self.visibility == "Private":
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


def has_full_directory_access(user):
	"""Full church profiles are for admins and for missionaries
	whose Directory Access Request an admin has approved. The
	shared data was collected by missionaries' hard labor, so it
	is not open by default: a tentmaker (or any missionary) asks,
	and an admin grants it."""
	roles = frappe.get_roles(user)
	if "System Manager" in roles or "Organization Admin" in roles:
		return True
	missionary = _missionary_for(user)
	if not missionary:
		return False
	return bool(
		frappe.db.exists(
			"Mit Directory Access Request",
			{"missionary": missionary.name, "status": "Approved"},
		)
	)


@frappe.whitelist(methods=["GET"])
@frappe.validate_and_sanitize_search_inputs
def search_churches(
	doctype: str, txt: str, searchfield: str, start: int, page_len: int, filters: dict
) -> list[tuple]:
	"""The churches that the user may name on a record (missionary_scope.check_links_in_reach): the Active
	Public ones and those they may open, with the place, which tells two churches of one name apart."""
	user = frappe.session.user
	church = frappe.qb.DocType("Mit Directory Church")
	like = f"%{txt}%"
	query = (
		frappe.qb.from_(church)
		.select(church.name, church.church_name, church.city, church.state_province, church.country)
		.where(
			church.church_name.like(like)
			| church.city.like(like)
			| church.country.like(like)
			| church.name.like(like)
		)
		.orderby(church.church_name)
		.offset(start)
		.limit(page_len)
	)
	if not has_full_directory_access(user):
		is_public = (church.status == "Active") & (church.visibility == "Public")
		query = query.where(is_public | church.name.isin(own_church_names(user) or [""]))
	return query.run()


def reads_only_public(user: str) -> bool:
	"""True when *user* reads churches only through the All row, as every signed-in user does. They list
	the Active Public churches, and only the fields at permission level 0: no email, phone, notes, updates
	or places to stay."""
	roles = set(frappe.get_roles(user)) - {"All"}
	return not any(
		perm.role in roles and perm.read and not perm.permlevel
		for perm in frappe.get_meta("Mit Directory Church").permissions
	)


def get_permission_query_conditions(user):
	if not user:
		user = frappe.session.user
	if has_full_directory_access(user):
		return ""
	if "Missionary" in frappe.get_roles(user):
		own = own_church_names(user)
		if not own:
			return "1=0"
		quoted = ", ".join(frappe.db.escape(name) for name in own)
		return f"`tabMit Directory Church`.`name` in ({quoted})"
	if reads_only_public(user):
		return (
			"`tabMit Directory Church`.`status` = 'Active' "
			"and `tabMit Directory Church`.`visibility` = 'Public'"
		)
	# Church and agency accounts are scoped by User Permissions
	# naming their church or their organization's churches.
	return ""


def has_permission(doc, ptype=None, user=None):
	"""The same rules as the list, but a user who reads only public churches opens none: the form's
	history and timeline show the values of the fields they cannot read. Frappe refuses when a hook
	returns a falsy value, so a rule that does not apply returns True."""
	if not user:
		user = frappe.session.user
	if has_full_directory_access(user):
		return True
	if "Missionary" in frappe.get_roles(user):
		return doc.name in own_church_names(user)
	return not reads_only_public(user)
