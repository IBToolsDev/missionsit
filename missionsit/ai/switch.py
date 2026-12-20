# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""The master AI switch on Mit Configs Settings, and who may connect an AI app over MCP.

AI is off until an admin turns it on. While it is off, Frappe's MCP server stays closed: AI apps such as
Claude or ChatGPT cannot connect. The switch never turns MCP on; System Settings stays the only owner of
enable_mcp. An AI app works with its user's permissions and can change records, and it sends what it
reads to whichever company the user signed in to, so only AI_ROLES may connect one, and System Managers
hear of every new connection.
"""

from urllib.parse import urlencode

import frappe
from frappe import _
from frappe.core.doctype.role.role import get_info_based_on_role
from frappe.utils import escape_html, get_link_to_form, get_url_to_list

SETTINGS = "Mit Configs Settings"
# The roles that manage Mit Configs Settings.
MANAGER_ROLES = ("System Manager", "Organization Admin")
# The role that an admin gives to the people who may connect an AI app.
AI_USER_ROLE = "Missions AI User"
# The roles that may connect an AI app over MCP.
AI_ROLES = (*MANAGER_ROLES, AI_USER_ROLE)
MCP_PATH = "/api/v2/mcp"
# The OAuth scope of an app that connects over MCP (frappe.mcp.access).
MCP_SCOPE = "mcp"


def get_setting(fieldname: str, doctype: str = SETTINGS) -> bool:
	"""A Check on a Single; False until a migrate has synced the doctype or the field."""
	if not frappe.db.exists("DocType", doctype) or not frappe.get_meta(doctype).has_field(fieldname):
		return False
	return bool(frappe.db.get_single_value(doctype, fieldname))


def is_ai_on() -> bool:
	"""True while Mit Configs Settings has AI turned on."""
	return get_setting("enabled")


def has_flow() -> bool:
	"""True on a Frappe that ships Flow, Frappe's AI agents."""
	return bool(frappe.db.exists("DocType", "Flow Agent"))


def is_updating() -> bool:
	"""True while an install, a migrate or a patch runs. Flow writes the rows that apps ship then."""
	return bool(frappe.flags.in_install or frappe.flags.in_migrate or frappe.flags.in_patch)


# --- MCP: open only while AI is on --------------------------------------------------------------------


def refuse_mcp_while_ai_off(doc, method=None) -> None:
	"""System Settings validate: refuse a person's change of enable_mcp to 1 while AI is off.

	Only that change; every other System Settings save goes through. An install, a patch or a migrate
	goes through too, so a Frappe step that opens MCP cannot stop an update; close_mcp_while_ai_off
	closes MCP again after the migrate.
	"""
	if is_updating():
		return
	if doc.get("enable_mcp") and doc.has_value_changed("enable_mcp") and not is_ai_on():
		frappe.throw(_("Turn on AI first, on the AI tab of Settings in Configs."), title=_("AI Is Off"))


def close_mcp() -> bool:
	"""Set System Settings enable_mcp to 0. True when MCP was open.

	It writes the value directly, so no other app's System Settings hook runs. On a Frappe without
	enable_mcp it does nothing.
	"""
	if not get_setting("enable_mcp", "System Settings"):
		return False
	from frappe.core.doctype.system_settings.system_settings import clear_system_settings_cache

	frappe.db.set_single_value("System Settings", "enable_mcp", 0)
	clear_system_settings_cache()
	return True


def close_mcp_while_ai_off() -> bool:
	"""after_migrate and AI turned off: keep MCP closed while AI is off. True when it closed MCP.

	It runs after every migrate because a Frappe patch can write enable_mcp directly.
	"""
	return not is_ai_on() and close_mcp()


def close_mcp_and_tell_system_managers() -> None:
	"""after_install and the upgrade patch: close MCP while AI is off and, when it was open, tell each
	System Manager why. The users of other apps on the site lose MCP too, so somebody must know."""
	if close_mcp_while_ai_off():
		tell_system_managers(
			_("MissionsIT turned off AI access (MCP) on this site"),
			get_mcp_closed_message(),
			SETTINGS,
			SETTINGS,
		)


def refuse_mcp_to_other_users() -> None:
	"""auth_hooks: only AI_ROLES may use Frappe's MCP server, however they signed in.

	Frappe's MCP server takes every desk user, the Missionary role included, with a session, an API key
	or an app's token. Removing the role takes effect at the next request. A guest goes on to Frappe's
	own 401, which starts an AI app's sign-in.
	"""
	request = getattr(frappe.local, "request", None)
	if not request or request.path.rstrip("/") != MCP_PATH or frappe.session.user in ("", "Guest"):
		return
	if not set(AI_ROLES) & set(frappe.get_roles()):
		raise frappe.PermissionError(
			_("Only a System Manager, an Organization Admin or a Missions AI User may connect an AI app.")
		)


def limit_new_app_to_ai_roles(doc, method=None) -> None:
	"""OAuth Client before_insert: a new MCP app with no Allowed Roles is for AI_ROLES only.

	Frappe lets a user sign in to an app only when they hold one of its Allowed Roles. Dynamic client
	registration, which every MCP client uses, saves an app with the "mcp" scope and no roles. Other apps
	keep Frappe's default, Desk User; an app made with roles keeps them; existing apps keep theirs.
	"""
	if MCP_SCOPE in (doc.scopes or "").split() and not doc.allowed_roles:
		for role in AI_ROLES:
			doc.append("allowed_roles", {"role": role})


# --- Telling System Managers --------------------------------------------------------------------------


def tell_system_managers(subject: str, message: str, document_type: str, document_name: str) -> None:
	"""Leave each System Manager a bell notice. *subject* and *message* are HTML."""
	notice = {
		"doctype": "Notification Log",
		"type": "Alert",
		"subject": subject,
		"email_content": message,
		"document_type": document_type,
		"document_name": document_name,
	}
	for user in set(get_info_based_on_role("System Manager", "name", ignore_permissions=True)):
		frappe.get_doc({**notice, "for_user": user}).insert(ignore_permissions=True)


def get_mcp_closed_message() -> str:
	"""Why MCP closed, who else loses it, and the way back."""
	paragraphs = [
		escape_html(
			_(
				"A Frappe update turned on AI access (MCP) for every site, so any desk user, missionaries "
				"included, could connect an AI app such as Claude or ChatGPT. MissionsIT turned it off and "
				"keeps it off until you turn on AI on the AI tab of Settings in Configs."
			)
		)
	]
	if other_apps := get_other_business_apps():
		paragraphs.append(
			escape_html(
				_("MCP is one setting for the whole site, so the users of {0} lose MCP too.").format(
					", ".join(other_apps)
				)
			)
		)
	paragraphs.append(
		_("To open MCP again, turn on AI in {0}, then tick Enable MCP in {1}.").format(
			get_link_to_form(SETTINGS), get_link_to_form("System Settings")
		)
	)
	paragraphs.append(
		escape_html(
			_(
				"Only a System Manager, an Organization Admin or a person with the Missions AI User role "
				"can connect an AI app."
			)
		)
	)
	return "".join(f"<p>{paragraph}</p>" for paragraph in paragraphs)


def get_other_business_apps() -> list[str]:
	"""Titles of the other apps on this site that people open from the Apps screen."""
	return [
		frappe.get_hooks("app_title", app_name=app)[0]
		for app in frappe.get_installed_apps()
		if app not in ("frappe", "missionsit") and frappe.get_hooks("add_to_apps_screen", app_name=app)
	]


def tell_system_managers_of_new_ai_app(doc, method=None) -> None:
	"""OAuth Bearer Token after_insert: tell each System Manager when a person first connects an app.

	Frappe stores a new token at every refresh, so only the first active token of a person and app
	counts; after a revoke, a new sign-in counts again. Any OAuth app counts, because MissionsIT cannot
	tell an AI app from another. The notice names the app's OAuth Client, never the token. The bell
	notice always comes; the email needs an outgoing email account, and without one it is logged,
	because the person's sign-in must not fail.
	"""
	others = {"user": doc.user, "client": doc.client, "status": "Active", "name": ("!=", doc.name)}
	if frappe.db.exists("OAuth Bearer Token", others):
		return

	subject = _("{0} connected an app to your missions site").format(escape_html(doc.user))
	message = get_ai_app_message(
		doc.user, doc.client, frappe.db.get_value("OAuth Client", doc.client, "app_name")
	)
	tell_system_managers(subject, message, "OAuth Client", doc.client)
	try:
		frappe.sendmail(
			recipients=get_info_based_on_role("System Manager", "email", ignore_permissions=True),
			subject=subject,
			message=message,
			reference_doctype="OAuth Client",
			reference_name=doc.client,
		)
	except frappe.OutgoingEmailError:
		frappe.log_error(_("Could not email System Managers that an AI app was connected"))


def get_ai_app_message(user: str, client: str, app_name: str | None) -> str:
	"""The notice of a new app: who, which app, and how to revoke it. The app chose its own name."""
	tokens = get_url_to_list("OAuth Bearer Token") + "?" + urlencode({"user": user, "client": client})
	paragraphs = [
		_("{0} connected an app, perhaps an AI app such as Claude or ChatGPT, to this site.").format(
			escape_html(user)
		),
		_("App: {0} (the name the app gave itself)").format(
			f"<strong>{escape_html(app_name or '')}</strong>"
		),
		_(
			"This app can now see and change what {0} can see and change, and it sends what it reads to "
			"the company behind it. If you did not expect this, revoke it: {1}."
		).format(
			escape_html(user),
			f'<a href="{escape_html(tokens)}">{escape_html(_("delete its tokens"))}</a>',
		),
		_("{0} lists every connected app.").format(get_link_to_form(SETTINGS)),
	]
	return "".join(f"<p>{paragraph}</p>" for paragraph in paragraphs)


def get_connected_apps() -> list[dict]:
	"""Each app with an active token: who connected it, its name, and when it was first and last used.
	For the AI Apps section of Mit Configs Settings."""
	if not frappe.db.exists("DocType", "OAuth Bearer Token"):
		return []
	apps = {}
	for token in frappe.get_all(
		"OAuth Bearer Token", filters={"status": "Active"}, fields=["user", "client", "creation", "modified"]
	):
		app = apps.setdefault(
			(token.user, token.client),
			frappe._dict(
				user=token.user, client=token.client, first_used=token.creation, last_used=token.modified
			),
		)
		app.first_used = min(app.first_used, token.creation)
		app.last_used = max(app.last_used, token.modified)
	names = dict(frappe.get_all("OAuth Client", fields=["name", "app_name"], as_list=True))
	for app in apps.values():
		app.app_name = names.get(app.client) or app.client
	return sorted(apps.values(), key=lambda app: app.last_used, reverse=True)
