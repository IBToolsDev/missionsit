# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""The master AI switch over Flow, and the rules that make Flow's defaults safe for missions data.

While AI is off, no Flow chat or trigger can start or go on, a guest's chat included, nobody but
Administrator can use an agent, and no knowledge source reads: no save or resync starts one, and turning AI
off turns off Auto Sync on every DocType source. An install, a migrate or a patch still writes the agents,
tools and triggers that apps ship.

While AI is on:
- a person's new chat asks before each change, instead of letting a second model approve it;
- a chat opened to Everyone stays with its owner, the people it is shared with and System Managers,
  unless the AI settings allow chats open to Everyone;
- nobody who is not signed in can chat with a public agent, and no agent can be made public, unless
  the AI settings allow public agents;
- an enabled trigger that watches what guests write, or runs as Administrator, saves with a warning;
- a memory that the AI writes is kept for its user only;
- no save or resync makes Flow copy a doctype that is blocked from Flow knowledge, and a source on other
  missions records saves with a warning.

These hooks work on Flow's documents and never import frappe.flow, so a Frappe without Flow never calls
them. Frappe asks every app's has_permission hook and refuses when any says no, so these only narrow
what Flow allows.
"""

from collections import defaultdict

import frappe
from frappe import _
from frappe.model import table_fields
from frappe.permissions import push_perm_check_log

from missionsit.ai.switch import MANAGER_ROLES, SETTINGS, get_setting, is_ai_on, is_updating

APP = "missionsit"
# Doctypes that guests write through missionsit's public pages, and the comments and emails that come in.
# Their text can hold instructions for an agent.
GUEST_DOCTYPES = (
	"Comment",
	"Communication",
	"Mit Contacts Supporter",
	"Mit Directory Access Request",
	"Mit Directory Church Submission",
	"Mit Marketplace Listing",
	"Mit Prayer Request",
	"Mit Stewardship Donation",
	"Mit Stewardship Online Gift",
	"Mit Stewardship Recurring Donation",
	"Mit Trips Application",
	"Payment Request",
)
# Frappe doctypes, and the payments app's, that hold people's data or copies of missions records.
PEOPLE_DOCTYPES = (
	"Access Log",
	"Activity Log",
	"Address",
	"Comment",
	"Communication",
	"Contact",
	"Data Import Log",
	"Deleted Document",
	"Email Group Member",
	"Email Queue",
	"Error Log",
	"Event",
	"File",
	"Integration Request",
	"Notification Log",
	"Payment Request",
	"ToDo",
	"User",
	"Version",
)
# Flow's own records of chats, memories and knowledge: what each person read with their own permissions,
# and what each knowledge source copied.
FLOW_DATA_DOCTYPES = (
	"Flow Agent Memory",
	"Flow Knowledge Chunk",
	"Flow Run",
	"Flow Session",
	"Flow Session Attachment",
	"Flow Session Message",
)
# Missionsit doctypes that hold public help or setup and name nobody. Every other missionsit doctype is
# recommended for blocking: almost all of them name a missionary, a supporter or a church, and a
# missionary's place and work can put them in danger.
PUBLIC_AND_SETUP_DOCTYPES = (
	"Mit Deputation Partnership Stage",
	"Mit Configs Faq",
	"Mit Stewardship Financial Period",
)
# What a knowledge source reads. Flow reads the source again when one of them changes.
READ_FIELDS = ("source_type", "content", "file", "url", "reference_doctype", "filters", "content_fields")


def is_flow_off() -> bool:
	"""True while AI is off, except in an install, a migrate or a patch, which must not stop."""
	return not is_ai_on() and not is_updating()


def is_flow_allowed() -> bool:
	"""False while Flow is off. Frappe shows the reason when a person's own check fails."""
	if is_flow_off():
		push_perm_check_log(_("AI is turned off on this site."))
		return False
	return True


def refuse_because_ai_is_off(exception: type[Exception] = frappe.ValidationError) -> None:
	"""Raise, and tell the person why. Flow's sync of an app's row skips a ValidationError and goes on."""
	frappe.throw(_("AI is turned off on this site."), exception, title=_("AI Is Off"))


# --- Agents ------------------------------------------------------------------------------------------


def has_agent_permission(doc, ptype=None, user=None) -> bool:
	"""Flow Agent has_permission: nobody uses an agent while AI is off, and a guest uses a public agent
	only when Mit Configs Settings allows public agents.

	Flow checks that the person may read the agent when a chat starts and at every turn.
	"""
	if not is_flow_allowed():
		return False
	if (user or frappe.session.user) == "Guest" and not get_setting("allow_public_agents"):
		push_perm_check_log(_("Public agents are turned off on this site."))
		return False
	return True


def agent_query_conditions(user=None, doctype=None) -> str:
	"""Flow Agent permission_query_conditions: while AI is off, no list shows an agent."""
	return "1 = 0" if is_flow_off() else ""


def check_agent(doc, method=None) -> None:
	"""Flow Agent validate: refuse a public agent unless Mit Configs Settings allows public agents,
	and warn about an agent that every Flow User may use.

	A guest's chat with a public agent runs its tools as Guest and approves every change by itself. An
	app's public agent fails its sync with this message, and Flow logs why.
	"""
	if doc.get("public") and not get_setting("allow_public_agents"):
		frappe.throw(
			_(
				"The AI settings in Configs do not allow public agents. A public agent lets people who are "
				"not signed in chat with it, and its tools run without asking."
			),
			title=_("Public Agents Are Off"),
		)
	if not is_updating() and doc.enabled and not doc.get("roles"):
		frappe.msgprint(
			_(
				"Every Flow User can use this agent, with their own permissions. Set Roles so that only "
				"the people who need it can use it."
			),
			_("Check This Agent"),
			indicator="orange",
		)


# --- Chats -------------------------------------------------------------------------------------------


def has_session_permission(doc, ptype=None, user=None) -> bool:
	"""Flow Session has_permission: while AI is off nobody starts or continues a chat; a guest's chat
	works only while public agents are allowed; a chat opened to Everyone stays private while chats open
	to Everyone are not allowed.

	People still read and delete their past chats while AI is off. Frappe never asks this hook about
	Administrator.
	"""
	user = user or frappe.session.user
	if ptype in ("create", "write") and not is_flow_allowed():
		return False
	if user == "Guest" and not get_setting("allow_public_agents"):
		return False
	if ptype == "read" and is_open_only_through_everyone(doc, user):
		push_perm_check_log(_("Chats open to Everyone are turned off on this site."))
		return False
	return True


def is_open_only_through_everyone(doc, user: str) -> bool:
	"""True when *user* may read the chat only because its owner opened it to Everyone, and the AI
	settings do not allow that.

	Flow opens a chat to Everyone with db_set, which runs no hook, so the read is the place to refuse.
	The owner, a person it is shared with and a System Manager still read it.
	"""
	if doc.get("general_access") != "Everyone" or user in (doc.owner, "Administrator"):
		return False
	if get_setting("allow_chats_for_everyone") or "System Manager" in frappe.get_roles(user):
		return False
	shared = {"share_doctype": doc.doctype, "share_name": doc.name, "user": user, "read": 1}
	return not frappe.db.exists("DocShare", shared)


def check_new_session(doc, method=None) -> None:
	"""Flow Session before_insert: refuse a new chat while AI is off or, from a guest, while public
	agents are not allowed; start a person's chat in Ask.

	Flow inserts every session with ignore_permissions, so the refusal also stops Administrator and
	triggers. Flow's default, Auto, lets a second AI model approve changes; the person may still choose
	another mode in the chat.
	"""
	if is_flow_off():
		refuse_because_ai_is_off(frappe.PermissionError)
	if frappe.session.user == "Guest" and not get_setting("allow_public_agents"):
		frappe.throw(_("Public agents are turned off on this site."), frappe.PermissionError)
	if doc.source == "Manual" and doc.approval_mode == "Auto":
		doc.approval_mode = "Ask"


def check_new_run(doc, method=None) -> None:
	"""Flow Run before_insert: refuse a turn of a chat while AI is off, and a guest's turn while public
	agents are not allowed.

	Each message to a chat inserts a Flow Run with ignore_permissions, and Flow skips the agent check for
	a guest's chat, so this is where a chat that started before AI was turned off stops.
	"""
	if is_flow_off():
		refuse_because_ai_is_off(frappe.PermissionError)
	owner = frappe.db.get_value("Flow Session", doc.session, "owner") if doc.session else None
	is_guest = "Guest" in (frappe.session.user, owner)
	if is_guest and not get_setting("allow_public_agents"):
		frappe.throw(_("Public agents are turned off on this site."), frappe.PermissionError)


# --- Memory ------------------------------------------------------------------------------------------


def keep_memory_per_user(doc, method=None) -> None:
	"""Flow Agent Memory before_insert: a memory that the AI writes from a chat is saved for that chat's
	user only.

	Flow shows an agent memory to everyone who uses the agent. Written from one person's chat, it could
	carry one missionary's records to every other user of the agent, and an agent's Roles do not say who
	holds them. A memory that an admin writes by hand stays as it is.
	"""
	if doc.scope == "Agent" and doc.source != "Manual":
		doc.scope = "User"
		doc.user = frappe.session.user


# --- Triggers ----------------------------------------------------------------------------------------


def check_trigger(doc, method=None) -> None:
	"""Flow Trigger before_validate: refuse an enabled trigger while AI is off; warn about a risky one
	while it is on.

	It runs before Flow's own validate. An update, and Flow's own sync of an app's trigger
	(system-generated, saved with ignore_permissions), save the triggers that apps ship as they are; an
	enabled one cannot start a chat while AI is off, because check_new_session refuses it.
	"""
	if is_updating() or (doc.is_system_generated and doc.flags.ignore_permissions):
		return
	if is_ai_on():
		if doc.enabled:
			for warning in get_trigger_warnings(doc):
				frappe.msgprint(warning, _("Check This Trigger"), indicator="orange")
	elif doc.enabled:
		refuse_because_ai_is_off()


def get_trigger_warnings(trigger) -> list[str]:
	"""Why a trigger needs a check: it watches text that guests write, or it runs as Administrator. A
	trigger's chat approves its own changes."""
	warnings = []
	if trigger.target_doctype in GUEST_DOCTYPES:
		warnings.append(
			_(
				"Guests write {0} records, and their text can hold instructions for the AI. A trigger's "
				"chat approves every change by itself, so give its agent only tools that read."
			).format(_(trigger.target_doctype))
		)
	if (trigger.run_as or trigger.owner) == "Administrator":
		warnings.append(
			_(
				"This trigger runs as Administrator, who can read and change everything, every "
				"missionary's records included. Set Run As to a user with only the roles that the "
				"trigger needs."
			)
		)
	return warnings


# --- Knowledge ---------------------------------------------------------------------------------------


def check_knowledge_source(doc, method=None) -> None:
	"""Flow Knowledge Source validate: no save makes Flow read a blocked doctype, or read while AI is
	off; a source on missions records that are not blocked saves with a warning.

	Flow reads a DocType source with frappe.get_all, which skips missionsit's rule that a Missionary
	reads only their own records, and gives its text to everyone who chats with an agent that has the
	knowledge base. It sends the text to the embedding model before it saves chunks, so a save is the
	last place to refuse. A rename or Auto Sync turned off still saves. An install, a migrate or a patch
	skips only the AI-off refusal.
	"""
	if not is_new_reading(doc):
		return
	reads_doctype = doc.source_type == "DocType"
	if reads_doctype and doc.reference_doctype in get_blocked_knowledge_doctypes():
		frappe.throw(
			_(
				"The AI settings in Configs block {0} from Flow knowledge, because Flow copies its records "
				"without checking who may read them."
			).format(_(doc.reference_doctype)),
			title=_("Blocked from Flow Knowledge"),
		)
	if is_flow_off():
		refuse_because_ai_is_off()
	if reads_doctype and is_missions_doctype(doc.reference_doctype):
		frappe.msgprint(
			_(
				"Flow copies the content fields of each {0} record that this source reads, and everyone "
				"who uses an agent with this knowledge can read them, whatever their own permissions. A "
				"Missionary would see other missionaries' records. Flow also sends the text to the "
				"embedding model. Set Roles on each agent that has this knowledge."
			).format(_(doc.reference_doctype)),
			_("Check This Knowledge Source"),
			indicator="orange",
		)


def is_new_reading(doc) -> bool:
	"""True when saving the source makes Flow read it and send its text to the embedding model again."""
	if doc.is_new() or (doc.auto_sync and doc.has_value_changed("auto_sync")):
		return True
	return any(doc.has_value_changed(field) for field in READ_FIELDS)


def has_knowledge_source_permission(doc, ptype=None, user=None) -> bool:
	"""Flow Knowledge Source has_permission: nobody changes or resyncs a source while AI is off, or a
	source that reads a blocked doctype. Reading and deleting still work. Flow's Resync button checks
	write, and Frappe never asks this hook about Administrator."""
	if ptype != "write":
		return True
	if not is_flow_allowed():
		return False
	if (
		doc.get("source_type") == "DocType"
		and doc.get("reference_doctype") in get_blocked_knowledge_doctypes()
	):
		push_perm_check_log(_("The AI settings in Configs block this doctype from Flow knowledge."))
		return False
	return True


def pause_knowledge_sync() -> int:
	"""Turn off Auto Sync on each DocType source that must not read: every one while AI is off, else
	those on a blocked doctype. Flow's daily sync reads only sources with Auto Sync on. Returns how many
	it turned off."""
	if not frappe.db.exists("DocType", "Flow Knowledge Source"):
		return 0
	filters = {"source_type": "DocType", "auto_sync": 1}
	if is_ai_on():
		filters["reference_doctype"] = ("in", list(get_blocked_knowledge_doctypes()))
	sources = frappe.get_all("Flow Knowledge Source", filters=filters, pluck="name")
	for source in sources:
		frappe.db.set_value("Flow Knowledge Source", source, "auto_sync", 0, update_modified=False)
	return len(sources)


def get_blocked_knowledge_doctypes() -> set[str]:
	"""The doctypes in Blocked from Flow Knowledge in the AI settings, and every missionsit doctype that holds
	missionary data, so that a doctype of a later release is blocked before anyone adds it."""
	return frappe.get_single(SETTINGS).blocked_doctypes | get_missions_data_doctypes()


def get_missions_data_doctypes() -> set[str]:
	"""Every missionsit doctype that is not a Single or in PUBLIC_AND_SETUP_DOCTYPES, child tables
	included."""
	return set(
		frappe.get_all(
			"DocType",
			filters={
				"module": ("in", frappe.get_module_list(APP)),
				"issingle": 0,
				"name": ("not in", PUBLIC_AND_SETUP_DOCTYPES),
			},
			pluck="name",
		)
	)


def is_missions_doctype(doctype: str | None) -> bool:
	"""True for a doctype of a missionsit module, or a Frappe or Flow doctype that holds people's data."""
	if doctype in get_frappe_people_doctypes():
		return True
	module = doctype and frappe.db.get_value("DocType", doctype, "module")
	return bool(module) and frappe.db.get_value("Module Def", module, "app_name") == APP


def get_recommended_knowledge_doctypes() -> list[str]:
	"""The doctypes that Blocked from Flow Knowledge recommends: every missionsit doctype that is not a
	Single or in PUBLIC_AND_SETUP_DOCTYPES, child tables included, and Frappe's and Flow's doctypes
	that hold people's data. Flow can read a child table on its own."""
	return sorted(get_missions_data_doctypes() | get_frappe_people_doctypes())


def get_frappe_people_doctypes() -> set[str]:
	"""PEOPLE_DOCTYPES, and FLOW_DATA_DOCTYPES on a Frappe with Flow, with their child tables, such as
	Contact Email. A doctype that this site lacks is left out."""
	named = [
		doctype for doctype in (*PEOPLE_DOCTYPES, *FLOW_DATA_DOCTYPES) if frappe.db.exists("DocType", doctype)
	]
	tables = get_field_options(named, table_fields)
	return {*named, *(child for parent in named for child in tables[parent])}


def get_field_options(doctypes: list[str], fieldtypes: tuple[str, ...]) -> defaultdict[str, set[str]]:
	"""The doctypes that each of *doctypes* names in its fields of *fieldtypes*, Custom Fields included."""
	options = defaultdict(set)
	if not doctypes:
		return options
	fieldtype = ("in", fieldtypes)
	rows = frappe.get_all(
		"DocField",
		filters={"parent": ("in", doctypes), "fieldtype": fieldtype},
		fields=["parent", "options"],
	) + frappe.get_all(
		"Custom Field",
		filters={"dt": ("in", doctypes), "fieldtype": fieldtype},
		fields=["dt as parent", "options"],
	)
	for row in rows:
		options[row.parent].add(row.options)
	return options


def fill_blocked_knowledge_doctypes() -> None:
	"""after_install and a patch: start an empty Blocked from Flow Knowledge with the recommended
	doctypes. A list with rows stays as it is, so it is safe to run again."""
	settings = frappe.get_single(SETTINGS)
	if not settings.blocked_knowledge_doctypes:
		add_recommended_knowledge_doctypes(settings)


def add_recommended_knowledge_doctypes(settings) -> int:
	"""Add each recommended doctype that Blocked from Flow Knowledge lacks, keep every row, and return
	how many it added."""
	blocked = settings.blocked_doctypes
	missing = [doctype for doctype in get_recommended_knowledge_doctypes() if doctype not in blocked]
	for doctype in missing:
		settings.append("blocked_knowledge_doctypes", {"document_type": doctype})
	if missing:
		settings.save(ignore_permissions=True)
	return len(missing)


def forget_missing_blocked_doctypes(app_name: str | None = None) -> None:
	"""after_migrate, and after_app_uninstall: delete each Blocked from Flow Knowledge row whose doctype
	is gone, because such a row fails every save of Mit Configs Settings."""
	if not frappe.db.table_exists("Mit Configs AI Blocked DocType"):
		return
	frappe.db.delete(
		"Mit Configs AI Blocked DocType",
		{"document_type": ("not in", frappe.get_all("DocType", pluck="name"))},
	)
	if app_name:
		frappe.db.commit()  # nosemgrep: frappe-manual-commit (an uninstall commits before its hooks)


@frappe.whitelist(methods=["POST"])
def use_recommended_knowledge_doctypes() -> int:
	"""Add the recommended doctypes that Blocked from Flow Knowledge lacks. Changes data.

	For System Managers and Organization Admins; it works while AI is off. It keeps every row, a row
	that an admin added included, and returns how many rows it added.
	"""
	frappe.only_for(MANAGER_ROLES, message=True)
	return add_recommended_knowledge_doctypes(frappe.get_single(SETTINGS))
