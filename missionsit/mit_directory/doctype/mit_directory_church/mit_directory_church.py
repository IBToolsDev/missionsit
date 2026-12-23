# Copyright (c) 2026, BaptistMissionsOS and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.permissions import get_allowed_docs_for_doctype, get_user_permissions, push_perm_check_log
from frappe.utils import get_fullname

from missionsit.missionary_scope import is_new, reach_conditions

CHURCH = "Mit Directory Church"
ORGANIZATION = "Mit Directory Organizations"
# These show the name of their church as their title, a copy that follows the church.
TITLED_BY_CHURCH = (
	"Mit Deputation Church Visit",
	"Mit Deputation Meeting Request",
	"Mit Deputation Love Offering",
	"Mit Directory Church Verification",
)
# The roles of a church's or an agency's own login. A User Permission says which churches are theirs.
ACCOUNT_ROLES = {"Missions Church User", "Agency User"}

from missionsit.countries import get_standard_name

# Tier 1 countries: a public church listing can put the church in danger. A church in one of them
# is always Private, however it was added. Names are spelled as in Frappe's Country list; a Country
# record with another spelling counts too (see is_restricted).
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

	def onload(self):
		# The form knows only the names of the record's owner, last editor and history.
		users = [self.verified_by, *(row.added_by for row in (*self.info_changes, *self.public_notes))]
		self.set_onload("user_names", {user: get_fullname(user) for user in set(users) if user})

	def on_update(self):
		if not self.get_doc_before_save() or not self.has_value_changed("church_name"):
			return
		for doctype in TITLED_BY_CHURCH:
			frappe.db.set_value(
				doctype, {"church": self.name}, "church_name", self.church_name, update_modified=False
			)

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
	churches = churches_for(user)
	if churches is not None:
		is_public = (church.status == "Active") & (church.visibility == "Public")
		query = query.where(is_public | church.name.isin(churches or [""]))
	return query.run()


def _get_reading_roles(user: str) -> set[str]:
	"""The roles of *user* that read churches in full, so not the All row, which every signed-in user has."""
	return {perm.role for perm in frappe.get_meta(CHURCH).permissions if perm.read and not perm.permlevel} & (
		set(frappe.get_roles(user)) - {"All"}
	)


def reads_only_public(user: str) -> bool:
	"""True when *user* reads churches only through the All row, as every signed-in user does. They list
	the Active Public churches, and only the fields at permission level 0: no email, phone, notes, updates
	or places to stay."""
	return not _get_reading_roles(user)


def is_account(user: str) -> bool:
	"""Whether *user* is a church's or an agency's own login, and has no other role that reads churches."""
	roles = _get_reading_roles(user)
	return bool(roles) and roles <= ACCOUNT_ROLES


def _get_allowed(doctype: str, user: str) -> list[str]:
	"""The records of *doctype* that the User Permissions of *user* name for churches."""
	return get_allowed_docs_for_doctype(get_user_permissions(user).get(doctype) or [], CHURCH)


def churches_for(user: str) -> set[str] | None:
	"""The churches that *user* opens in full; None when nothing limits them. An admin and an approved
	missionary open every church, and another missionary their own. A church or agency account opens those
	that its User Permissions name, and those of an organization that they name."""
	if has_full_directory_access(user):
		return None
	if "Missionary" in frappe.get_roles(user):
		return own_church_names(user)
	if reads_only_public(user):
		return set()
	if not is_account(user):
		return None
	churches = set(_get_allowed(CHURCH, user))
	if organizations := _get_allowed(ORGANIZATION, user):
		churches.update(frappe.get_all(CHURCH, filters={"organization": ["in", organizations]}, pluck="name"))
	return churches


def get_permission_query_conditions(user):
	user = user or frappe.session.user
	churches = churches_for(user)
	if churches is not None and reads_only_public(user):
		return f"`tab{CHURCH}`.`status` = 'Active' and `tab{CHURCH}`.`visibility` = 'Public'"
	return reach_conditions(f"`tab{CHURCH}`.`name`", churches)


def has_permission(doc, ptype=None, user=None):
	"""The same rules as the list, but a user who reads only public churches opens none: the form's
	history and timeline show the values of the fields they cannot read. An account adds a church only for
	an organization of its own, because it could not open another one. Frappe refuses when a hook returns a
	falsy value, so a rule that does not apply returns True."""
	user = user or frappe.session.user
	if is_new(doc, ptype) and is_account(user):
		if doc.get("organization") in _get_allowed(ORGANIZATION, user):
			return True
		push_perm_check_log(
			_("Your account adds churches only for its own organization, so choose that organization first.")
		)
		return False
	churches = churches_for(user)
	return churches is None or doc.name in churches


def may_add_church(user: str) -> bool:
	"""Whether has_permission lets *user*, whose roles add churches, add one. It does not let a missionary
	without access to the directory, nor an account that has no organization."""
	return churches_for(user) is None or (is_account(user) and bool(_get_allowed(ORGANIZATION, user)))


def hide_new_church(bootinfo) -> None:
	"""extend_bootinfo: offer "Create a new Church" only to a user who may add one."""
	if CHURCH in bootinfo.user.can_create and not may_add_church(frappe.session.user):
		bootinfo.user.can_create.remove(CHURCH)


def tell_about_account_without_church(doc, method=None) -> None:
	"""on_update of a User: tell the administrator what a church or agency account still needs."""
	if "System Manager" in frappe.get_roles() and is_account(doc.name) and not churches_for(doc.name):
		frappe.msgprint(
			_(
				"{0} sees no churches yet. Add a User Permission that names their church, or their organization."
			).format(doc.name),
			indicator="orange",
		)
