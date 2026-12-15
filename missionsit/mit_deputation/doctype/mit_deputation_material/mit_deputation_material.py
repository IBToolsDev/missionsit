# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Material: prayer cards, display boards, DVDs and the rest a missionary takes to churches.

How many are on hand is never typed in: it is what has been received, less what the church
visits say was handed out (their Materials table). A cancelled visit hands nothing out.
"""

import frappe
from frappe.model.document import Document
from frappe.query_builder.functions import Coalesce, Sum
from frappe.utils import cint

from missionsit.mit_deputation import permissions

MATERIAL = "Mit Deputation Material"


class MitDeputationMaterial(Document):
	"""One kind of material and how many are left."""

	def validate(self):
		permissions.set_own_missionary(self)
		self.handed_out = handed_out(self.name) if not self.is_new() else 0
		self.on_hand = cint(self.quantity_received) - cint(self.handed_out)


def handed_out(material: str) -> int:
	"""How many of *material* the missionary's visits (other than cancelled ones) handed out."""
	row = frappe.qb.DocType("Mit Deputation Visit Material")
	visit = frappe.qb.DocType("Mit Deputation Church Visit")
	total = (
		frappe.qb.from_(row)
		.join(visit)
		.on(visit.name == row.parent)
		.select(Coalesce(Sum(row.quantity), 0))
		.where(row.parenttype == "Mit Deputation Church Visit")
		.where(row.material == material)
		.where(visit.status != "Cancelled")
	).run()
	return cint(total[0][0]) if total else 0


def refresh_counts(materials) -> None:
	"""Work out again what is handed out and on hand for each of *materials*."""
	for name in {m for m in materials if m}:
		received = frappe.db.get_value(MATERIAL, name, "quantity_received")
		if received is None:
			continue
		out = handed_out(name)
		frappe.db.set_value(
			MATERIAL, name, {"handed_out": out, "on_hand": cint(received) - out}, update_modified=False
		)


def get_permission_query_conditions(user: str) -> str:
	return permissions.query_conditions(MATERIAL, user)


def has_permission(doc, user: str, permission_type: str = "read") -> bool:
	return permissions.has_missionary_permission(doc, user, permission_type)
