# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Donation: a recorded gift from a supporter to a missionary fund."""

import frappe
from frappe.model.document import Document
from frappe.utils import flt

from missionsit.mit_correspondence.doctype.mit_correspondence_gift_thank_you.mit_correspondence_gift_thank_you import (
	refresh_thanks,
)
from missionsit.mit_stewardship.doctype.mit_stewardship_fund.mit_stewardship_fund import fill_fund

DONATION = "Mit Stewardship Donation"
SUPPORTER = "Mit Contacts Supporter"
TASK = "Mit Correspondence Ministry Task"


class MitStewardshipDonation(Document):
	"""A recorded gift from a supporter to a missionary fund."""

	def validate(self):
		if flt(self.amount) <= 0:
			frappe.throw(frappe._("Donation amount must be greater than zero."))
		self._sync_missionary_from_supporter()
		fill_fund(self)

	def _sync_missionary_from_supporter(self):
		"""Set missionary from the supporter record when not already set."""
		if not self.missionary and self.supporter:
			self.missionary = frappe.db.get_value("Mit Contacts Supporter", self.supporter, "missionary")


def mark_first_gift(doc, method=None):
	"""before_save: set is_first_gift when the supporter, of a new gift or a corrected one, has no other gift."""
	if doc.has_value_changed("supporter"):
		others = {"supporter": doc.supporter, "name": ["!=", doc.name]}
		doc.is_first_gift = 0 if frappe.db.exists(DONATION, others) else 1
	else:
		# Set when another gift of the supporter goes, also while this form is open.
		doc.is_first_gift = doc.get_doc_before_save().is_first_gift


def create_thank_you_task(doc, method=None):
	"""Create a Thank You Ministry Task when a first gift is recorded. Runs on after_insert."""
	if not has_first_gift_task(doc):
		return
	task = frappe.get_doc(
		{
			"doctype": TASK,
			**get_first_gift_task(doc),
			"due_date": frappe.utils.add_days(frappe.utils.today(), 3),
			"status": "Open",
			"priority": "High",
		}
	)
	task.insert(ignore_permissions=True)


def has_first_gift_task(gift) -> bool:
	"""Whether *gift* asks for a task: a first gift, of a supporter who is not marked Do Not Contact."""
	return bool(gift.is_first_gift) and (
		frappe.db.get_value(SUPPORTER, gift.supporter, "status") != "Do Not Contact"
	)


def get_first_gift_task(gift) -> dict:
	"""Whom the task for the first gift *gift* thanks, and whose task it is."""
	who = frappe.db.get_value(SUPPORTER, gift.supporter, "full_name") or gift.supporter
	return {
		# A long name must not keep the gift from being recorded.
		"title": frappe._("Thank {0} for their first gift").format(who)[:140],
		"task_type": "Thank You",
		"tag": "Thank",
		"supporter": gift.supporter,
		"missionary": gift.missionary,
	}


def refresh_thank_you_task(doc, method=None) -> None:
	"""on_update: when a gift goes to another supporter or missionary, the open task for a first gift goes with
	it. It stays with the first supporter when another gift of theirs is now the first."""
	before = doc.get_doc_before_save()
	if not before or (before.supporter, before.missionary) == (doc.supporter, doc.missionary):
		return
	is_moved = before.supporter != doc.supporter
	tasks = []
	if before.is_first_gift and not (is_moved and pass_on_first_gift(before)):
		tasks = get_open_tasks(before)
	if not has_first_gift_task(doc):
		cancel_tasks(tasks)
	elif tasks:
		for name in tasks:
			frappe.get_doc(TASK, name).update(get_first_gift_task(doc)).save(ignore_permissions=True)
	elif is_moved:
		create_thank_you_task(doc)


def drop_first_gift(doc, method=None) -> None:
	"""after_delete: the supporter's next gift is now the first and keeps the open task. Without one there is
	nothing left to thank for."""
	if doc.is_first_gift and not pass_on_first_gift(doc):
		cancel_tasks(get_open_tasks(doc))


def pass_on_first_gift(gift) -> bool:
	"""Mark the next gift of the supporter whose first *gift* is gone. False when they have none."""
	left = frappe.get_all(
		DONATION, filters={"supporter": gift.supporter}, order_by="creation asc", limit=1, pluck="name"
	)
	for name in left:
		frappe.db.set_value(DONATION, name, "is_first_gift", 1, update_modified=False)
		refresh_thanks(name)
	return bool(left)


def get_open_tasks(gift) -> list[str]:
	"""The open tasks to thank for the first gift *gift*."""
	about = get_first_gift_task(gift)
	del about["title"]
	return frappe.get_all(TASK, filters={**about, "status": "Open"}, pluck="name")


def cancel_tasks(names: list[str]) -> None:
	for name in names:
		frappe.db.set_value(TASK, name, "status", "Cancelled")
