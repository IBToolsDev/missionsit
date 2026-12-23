# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Gift Thank You: one gift that needs thanks, how the supporter was thanked, and when.

A thank-you is made for each gift as it is recorded: a one-time gift, or the first gift of a recurring
schedule. A gift entered long after its date (Skip Gifts Older Than in the Correspondence settings), as an
import of old gifts is, and a gift from a supporter marked Do Not Contact get none. The first time it is
marked Thanked it writes one Correspondence Log entry, and for a supporter's first gift it completes the
"Thank them for their first gift" task, so the two do not ask twice. The thank-you belongs to the missionary of its gift
(missionsit.missionary_scope). It follows a gift that is corrected, until it is Thanked: then it keeps who was
thanked, and for how much.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import add_days, date_diff, escape_html, getdate, now_datetime, today

from missionsit.missionary_scope import missionary_for
from missionsit.mit_configs.settings import ModuleSettings

THANKS = "Mit Correspondence Gift Thank You"
DONATION = "Mit Stewardship Donation"
SUPPORTER = "Mit Contacts Supporter"
LOG = "Mit Correspondence Log"
TASK = "Mit Correspondence Ministry Task"
SETTINGS = ModuleSettings("Mit Configs Correspondence Settings")
# What a thank-you takes from its gift.
GIFT_FIELDS = ("supporter", "missionary", "amount", "currency", "donation_date", "is_first_gift")
LOG_TYPE = {
	"Email": "Email",
	"Card": "Thank You Card",
	"Phone Call": "Phone Call",
	"Visit": "Visit",
	"Text Message": "Text Message",
}


class MitCorrespondenceGiftThankYou(Document):
	"""The thanks for one gift."""

	def before_validate(self):
		gift = frappe.db.get_value(DONATION, self.donation, GIFT_FIELDS, as_dict=True)
		if not gift:
			return
		if self.status == self.get_value_before_save("status") == "Thanked":
			# It keeps who was thanked, and for how much. Only its missionary is still the gift's.
			before = self.get_doc_before_save()
			gift.update({field: before.get(field) for field in GIFT_FIELDS if field != "missionary"})
		elif self.supporter and self.supporter != gift.supporter:
			# It was written to the first supporter, and may name them.
			self.message = None
		if self.due_date and self.donation_date and gift.donation_date:
			# The time left to thank moves with a corrected gift date.
			self.due_date = add_days(self.due_date, date_diff(gift.donation_date, self.donation_date))
		self.update(gift)
		self.supporter_name = frappe.db.get_value(SUPPORTER, gift.supporter, "full_name")
		self.due_date = self.due_date or add_days(gift.donation_date or today(), SETTINGS.thank_days)

	def validate(self):
		own = missionary_for(frappe.session.user)
		if own is not None and not self.flags.ignore_permissions and self.missionary != own:
			frappe.throw(_("Thank only the gifts to your own ministry."), frappe.PermissionError)
		if self.status == "Thanked" and not self.thanked_on:
			self.thanked_on, self.thanked_by_user = today(), frappe.session.user
		if self.status != "Thanked":
			self.thanked_on = self.thanked_by_user = None

	def on_update(self):
		if self.status == "Thanked" and not self.correspondence_log:
			self.db_set("correspondence_log", self._log(), update_modified=False)
			if self.is_first_gift:
				self._complete_first_gift_task()

	def _log(self) -> str:
		"""Log the thanks under the supporter's missionary, whose contact the supporter is."""
		return (
			frappe.get_doc(
				{
					"doctype": LOG,
					"missionary": frappe.db.get_value(SUPPORTER, self.supporter, "missionary"),
					"supporter": self.supporter,
					"correspondence_date": self.thanked_on,
					"correspondence_type": LOG_TYPE.get(self.thank_by, "Letter"),
					"direction": "Outgoing",
					"subject": _("Thanks for the gift of {0}").format(
						frappe.format_value(self.amount, {"fieldtype": "Currency", "options": self.currency})
					),
					"notes": self.message,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def _complete_first_gift_task(self) -> None:
		"""Complete the open task that Donation makes for a first gift (tag Thank)."""
		for name in frappe.get_all(
			TASK,
			filters={"supporter": self.supporter, "task_type": "Thank You", "tag": "Thank", "status": "Open"},
			pluck="name",
		):
			frappe.db.set_value(TASK, name, {"status": "Completed", "completed_on": now_datetime()})

	def send_email(self) -> None:
		"""Email the message to the supporter, and mark the gift Thanked by Email."""
		if self.status == "Thanked":
			frappe.throw(_("This gift has been thanked already."))
		self.before_validate()
		email, status = frappe.db.get_value(SUPPORTER, self.supporter, ["email", "status"])
		if status == "Do Not Contact":
			frappe.throw(_("{0} is marked Do Not Contact.").format(self.supporter_name or self.supporter))
		if not email:
			frappe.throw(_("{0} has no email address.").format(self.supporter_name or self.supporter))
		if not (self.message or "").strip():
			frappe.throw(_("Write the message first."))
		frappe.sendmail(
			recipients=[email],
			subject=_("Thank you"),
			message="".join(
				f"<p>{escape_html(line)}</p>" for line in self.message.splitlines() if line.strip()
			),
			reference_doctype=self.doctype,
			reference_name=self.name,
		)
		self.status, self.thank_by = "Thanked", "Email"
		self.save()


def make_for_gift(doc, method=None) -> None:
	"""after_insert of a Donation: a thank-you for the gift, unless it is a later gift of a recurring schedule,
	was entered long after its date, or comes from a supporter marked Do Not Contact."""
	if not doc.supporter or (doc.is_recurring and not _starts_schedule(doc)):
		return
	if doc.donation_date and date_diff(today(), doc.donation_date) > SETTINGS.thank_window_days:
		return
	if frappe.db.get_value(SUPPORTER, doc.supporter, "status") == "Do Not Contact":
		return
	if frappe.db.exists(THANKS, {"donation": doc.name}):
		return
	frappe.get_doc({"doctype": THANKS, "donation": doc.name}).insert(ignore_permissions=True)


def refresh_for_gift(doc, method=None) -> None:
	"""on_update of a Donation: its thank-you follows a gift that is corrected."""
	if doc.get_doc_before_save() and any(doc.has_value_changed(field) for field in GIFT_FIELDS):
		refresh_thanks(doc.name)


def refresh_thanks(gift: str) -> None:
	"""Save the thank-you of *gift* again, which takes what the gift says now."""
	for name in frappe.get_all(THANKS, filters={"donation": gift}, pluck="name"):
		frappe.get_doc(THANKS, name).save(ignore_permissions=True)


def _starts_schedule(doc) -> bool:
	"""True for the first gift of its recurring schedule, or of the supporter when it names no schedule."""
	if not doc.recurring_donation:
		return bool(doc.is_first_gift)
	return frappe.db.count(DONATION, {"recurring_donation": doc.recurring_donation}) <= 1


def remove_for_gift(doc, method=None) -> None:
	"""on_trash of a Donation: its thank-you goes with it. The log of a thanks already given stays."""
	for name in frappe.get_all(THANKS, filters={"donation": doc.name}, pluck="name"):
		frappe.delete_doc(THANKS, name, ignore_permissions=True)


@frappe.whitelist(methods=["POST"])
def email_thanks(name: str) -> None:
	"""Email the thank-you *name* to its supporter, and mark it Thanked. Changes data."""
	doc = frappe.get_doc(THANKS, name)
	doc.check_permission("write")
	doc.send_email()


def get_thanked_within(days: int, since) -> tuple[int, int]:
	"""Of the gifts thanked since *since*, how many were thanked within *days* of the gift, and how many in
	all, read with the user's rights."""
	rows = frappe.get_list(
		THANKS,
		filters={"status": "Thanked", "thanked_on": [">=", getdate(since)]},
		fields=["thanked_on", "donation_date"],
	)
	quick = sum(1 for r in rows if r.donation_date and date_diff(r.thanked_on, r.donation_date) <= days)
	return quick, len(rows)
