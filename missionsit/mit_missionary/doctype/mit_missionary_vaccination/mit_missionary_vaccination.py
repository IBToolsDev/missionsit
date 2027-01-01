# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Vaccination records in the Missionary module."""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate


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
		"""Earlier shots of the same vaccine for the same person need no booster now: this shot is it."""
		earlier = frappe.get_all(
			self.doctype,
			filters={
				"name": ["!=", self.name],
				"missionary": self.missionary,
				"household_member": self.household_member or ["is", "not set"],
				"vaccine": self.vaccine,
				"given_on": ["<", self.given_on],
				"is_booster_done": 0,
			},
			pluck="name",
		)
		for name in earlier:
			frappe.db.set_value(self.doctype, name, "is_booster_done", 1, update_modified=False)
