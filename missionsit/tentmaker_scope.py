# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""What a Tentmaker's records take from them: a new record is under their own name. Who reaches which record is
decided in missionsit.reach."""

import frappe

from missionsit.reach import TENTMAKER, is_unlimited


def tentmaker_for(user: str) -> str | None:
	"""The Tentmaker record of *user*, "" when they have none yet, or None when they are not a Tentmaker or
	are a System Manager."""
	if is_unlimited(user) or "Tentmaker" not in frappe.get_roles(user):
		return None
	return frappe.db.get_value(TENTMAKER, {"user": user}, "name") or ""


def fill_own_tentmaker(doc, method=None) -> None:
	"""before_validate: a Tentmaker's new record is under their own name."""
	tentmaker = tentmaker_for(frappe.session.user)
	if tentmaker and not doc.get("tentmaker"):
		doc.tentmaker = tentmaker
