# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Vaccination records in the Missionary module."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate

# A change to one of these changes which shots this one covers.
COVER_FIELDS = ("missionary", "household_member", "vaccine", "given_on")


class MitMissionaryVaccination(Document):
	"""Vaccination: one shot given to a missionary or a member of their household, and when the booster is due."""

	def validate(self):
		if self.booster_due_date and getdate(self.booster_due_date) < getdate(self.given_on):
			frappe.throw(_("The Booster Due Date must be after the date the shot was given."))
		if self.household_member and (
			frappe.db.get_value("Mit Missionary Household", self.household_member, "missionary")
			!= self.missionary
		):
			frappe.throw(_("{0} is not in this missionary's household.").format(self.household_member))

	def on_update(self):
		"""Earlier shots of the same vaccine for the same person need no booster now: this shot is it. A shot
		entered after a later one needs none either. "Other" holds different vaccines, so it clears nothing."""
		before = self.get_doc_before_save()
		if before and any(before.get(field) != self.get(field) for field in COVER_FIELDS):
			reopen_newest_shot(before)
		if self.vaccine == "Other":
			return
		earlier = frappe.get_all(
			self.doctype,
			filters={
				**same_shots(self),
				"name": ["!=", self.name],
				"given_on": ["<", self.given_on],
				"is_booster_done": 0,
			},
			pluck="name",
		)
		# A person may tick or clear the box, so a form that is open on another shot has to be read again.
		for name in earlier:
			frappe.db.set_value(self.doctype, name, "is_booster_done", 1)
		if frappe.db.exists(self.doctype, {**same_shots(self), "given_on": [">", self.given_on]}):
			self.db_set("is_booster_done", 1, update_modified=False)

	def after_delete(self):
		reopen_newest_shot(self)


def same_shots(shot) -> dict:
	"""The filters for the shots of one vaccine for one person."""
	return {
		"missionary": shot.missionary,
		"household_member": shot.household_member or ["is", "not set"],
		"vaccine": shot.vaccine,
	}


def reopen_newest_shot(gone) -> None:
	"""A later shot *gone*, deleted or corrected, no longer covers the newest one left, so its booster is due
	again. A tick on any other shot stays: a person may have set it by hand."""
	if gone.vaccine == "Other":
		return
	newest = frappe.get_all(
		gone.doctype,
		filters={**same_shots(gone), "name": ["!=", gone.name]},
		fields=["name", "given_on"],
		order_by="given_on desc, creation desc",
		limit=1,
	)
	if newest and getdate(newest[0].given_on) < getdate(gone.given_on):
		frappe.db.set_value(gone.doctype, newest[0].name, "is_booster_done", 0)
