# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""A privacy label on each Flow Model: where a model sends missions data and what its provider may do
with it. Flow owns providers and models; missionsit only adds the label and stamps who set it. A Frappe
without Flow gets none.
"""

import frappe
from frappe import N_
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.utils import now_datetime

from missionsit.ai.switch import has_flow

DEFAULT_LABEL = N_("Unknown")
PRIVACY_LABELS = (DEFAULT_LABEL, N_("May train"), N_("No training"), N_("Zero retention"), N_("Local"))
LABEL_FIELD = "missions_privacy_label"
BY_FIELD = "missions_privacy_label_by"
ON_FIELD = "missions_privacy_label_on"

PRIVACY_LABEL_FIELDS = {
	"Flow Model": [
		{
			"fieldname": LABEL_FIELD,
			"fieldtype": "Select",
			"label": N_("Privacy Label"),
			"options": "\n".join(PRIVACY_LABELS),
			"default": DEFAULT_LABEL,
			"description": N_("Who sees what this model is sent. Set it from the provider's terms."),
			"insert_after": "extra_params",
			"no_copy": 1,
		},
		{
			"fieldname": BY_FIELD,
			"fieldtype": "Link",
			"options": "User",
			"label": N_("Label Set By"),
			"read_only": 1,
			"no_copy": 1,
			"insert_after": LABEL_FIELD,
		},
		{
			"fieldname": ON_FIELD,
			"fieldtype": "Datetime",
			"label": N_("Label Set On"),
			"read_only": 1,
			"no_copy": 1,
			"insert_after": BY_FIELD,
		},
	]
}


def add_privacy_label_field() -> None:
	"""after_install, after_migrate and a patch: add the label to Flow Model. It does nothing without Flow.

	Not a fixture: a Custom Field fixture for a doctype that a Frappe lacks breaks migrate. Safe to
	repeat, because Frappe leaves a field that already matches.
	"""
	if has_flow():
		create_custom_fields(PRIVACY_LABEL_FIELDS)


def stamp_privacy_label(doc, method=None) -> None:
	"""Flow Model validate: stamp who changed the label and when.

	A save that keeps the label keeps its stamp, so a save over REST cannot rewrite it. A new model
	starts at Unknown, which nobody set. The field arrives with the first migrate, so skip until then.
	"""
	if not doc.meta.has_field(LABEL_FIELD):
		return

	before = doc.get_doc_before_save()
	previous = before.get(LABEL_FIELD) if before else None

	if (doc.get(LABEL_FIELD) or DEFAULT_LABEL) != (previous or DEFAULT_LABEL):
		doc.update({BY_FIELD: frappe.session.user, ON_FIELD: now_datetime()})
	else:
		doc.update({field: before.get(field) if before else None for field in (BY_FIELD, ON_FIELD)})


def sync_agents_on_model(doc, method=None) -> None:
	"""Flow Model on_update: write missionsit's agents when a chat model is saved, so they need no migrate.

	Flow writes them after each migrate too. An embedding model runs no agent.
	"""
	if doc.enabled and not doc.embedding and has_flow():
		from missionsit.ai import flow

		flow.sync_agents()
