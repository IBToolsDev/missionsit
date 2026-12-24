# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Church Visit: a deputation or support visit from a missionary to a church."""

import frappe
from frappe.model.document import Document

from missionsit.mit_deputation import permissions
from missionsit.mit_deputation.doctype.mit_deputation_material.mit_deputation_material import refresh_counts

REQUEST = "Mit Deputation Meeting Request"


class MitDeputationChurchVisit(Document):
	"""A deputation or support visit from a missionary to a church."""

	def validate(self):
		permissions.set_own_missionary(self)
		if self.outcome == "Follow-up Needed" and not self.follow_up_task:
			self._create_follow_up_task()

	def on_update(self):
		if self.status == "Cancelled" and self.has_value_changed("status"):
			# A request that this visit was booked from waits for the church again.
			for name in frappe.get_all(REQUEST, filters={"church_visit": self.name}, pluck="name"):
				frappe.get_doc(REQUEST, name).save(ignore_permissions=True)
		# The materials this visit hands out come off what the missionary has on hand.
		before = self.get_doc_before_save()
		refresh_counts(
			[row.material for row in self.get("materials", [])]
			+ [row.material for row in (before.get("materials", []) if before else [])]
		)

	def on_trash(self):
		self._materials_to_refresh = [row.material for row in self.get("materials", [])]

	def after_delete(self):
		refresh_counts(getattr(self, "_materials_to_refresh", []))

	def _create_follow_up_task(self):
		"""Create a Ministry Task for follow-up and link it back."""
		task = frappe.get_doc(
			{
				"doctype": "Mit Correspondence Ministry Task",
				"title": frappe._("Follow up with {0}").format(self.church_name or self.church),
				"task_type": "Visit",
				"tag": "Follow-up",
				"missionary": self.missionary,
				"due_date": frappe.utils.add_days(frappe.utils.today(), 7),
				"status": "Open",
				"priority": "Medium",
			}
		)
		task.insert(ignore_permissions=True)
		self.follow_up_task = task.name


def get_permission_query_conditions(user: str) -> str:
	return permissions.query_conditions("Mit Deputation Church Visit", user)


def has_permission(doc, user: str, permission_type: str = "read") -> bool:
	return permissions.has_missionary_permission(doc, user, permission_type)
