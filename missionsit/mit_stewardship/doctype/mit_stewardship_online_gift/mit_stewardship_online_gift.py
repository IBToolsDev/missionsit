# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Online Gift: one try to give by card or PayPal on a gift page.

It starts Pending and becomes Paid, with a Donation, only when the gateway charged its exact amount. A charge
of another amount, a second charge, or one that could not be recorded waits as Needs Review: an admin checks it
at the gateway, then records what was charged or closes it. Only the app makes these records
(missionsit.mit_stewardship.online_giving).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import escape_html, fmt_money, today
from frappe.utils.user import get_users_with_role

from missionsit.mit_stewardship.online_giving import PAGE, get_charge
from missionsit.reach import get_staff

DONATION = "Mit Stewardship Donation"
SUPPORTER = "Mit Contacts Supporter"
PAID_STATUSES = ("Completed", "Paid")


class MitStewardshipOnlineGift(Document):
	"""One try to give by card or PayPal on a gift page."""

	def on_payment_authorized(self, status: str | None = None) -> str:
		"""The Payments app calls this when the gateway is done. Returns where the giver goes next."""
		if status in PAID_STATUSES:
			self.record_charge()
		slug = frappe.db.get_value(PAGE, self.donation_page, "slug")
		thanks = "paid" if self.status == "Paid" else "review"
		return f"/donate/{slug}?thanks={thanks}"

	def record_charge(self) -> None:
		"""Record the newest charge once, when it is what the giver chose. Else ask an admin to look."""
		# The lock makes a second call for the same gift wait for the first.
		frappe.db.get_value(self.doctype, self.name, "status", for_update=True)
		self.reload()
		charge = get_charge(self)
		if charge and charge.name == self.transaction_reference:
			return
		if self.status != "Pending":
			self.ask_for_review(charge, _("The gateway charged this gift again."))
		elif not charge:
			self.ask_for_review(charge, _("The gateway says it is paid, but no completed payment was found."))
		elif (charge.amount, charge.currency) != (self.amount, self.currency):
			self.ask_for_review(charge, _("The gateway charged another amount than the giver chose."))
		else:
			self.make_donation(charge)

	def make_donation(self, charge) -> None:
		"""Record *charge* as a Donation. The money is charged already, so an error must not hide it."""
		frappe.db.savepoint("online_gift")
		try:
			supporter = self.find_or_make_supporter()
			donation = frappe.get_doc(
				{
					"doctype": DONATION,
					"supporter": supporter,
					"missionary": self.missionary,
					"fund": self.fund,
					"amount": charge.amount,
					"currency": charge.currency,
					"donation_date": today(),
					"payment_method": "Online",
					"reference": charge.name,
					"donation_page": self.donation_page,
				}
			).insert(ignore_permissions=True)
		except Exception:
			frappe.db.rollback(save_point="online_gift")
			frappe.log_error(title="Online gift not recorded", message=frappe.get_traceback())
			self.ask_for_review(charge, _("The gift was charged, but it could not be recorded."))
			return
		self.update(
			{
				"status": "Paid",
				"supporter": supporter,
				"donation": donation.name,
				"transaction_reference": charge.name,
				"review_note": None,
			}
		)
		self.save(ignore_permissions=True)
		self.send_receipt(donation)

	def find_or_make_supporter(self) -> str:
		"""The missionary's supporter with this email, made from the gift when there is none. A gift gives no
		consent to other emails."""
		found = frappe.db.get_value(SUPPORTER, {"missionary": self.missionary, "email": self.email})
		if found:
			return found
		first, _space, last = self.giver_name.partition(" ")
		return (
			frappe.get_doc(
				{
					"doctype": SUPPORTER,
					"missionary": self.missionary,
					"full_name": self.giver_name,
					"first_name": first,
					"last_name": last,
					"email": self.email,
				}
			)
			.insert(ignore_permissions=True)
			.name
		)

	def send_receipt(self, donation) -> None:
		"""Email the giver a receipt. Without one the gift stays under Receipts to send."""
		amount = fmt_money(donation.amount, currency=donation.currency)
		title = frappe.db.get_value(PAGE, self.donation_page, "title")
		try:
			frappe.sendmail(
				recipients=[self.email],
				subject=_("Receipt for your gift"),
				message="".join(
					f"<p>{escape_html(line)}</p>"
					for line in (
						_("Dear {0},").format(self.giver_name),
						_("Thank you for your gift of {0} for {1}.").format(amount, title),
						_("Date: {0}. Reference: {1}.").format(
							frappe.format_value(donation.donation_date, {"fieldtype": "Date"}), donation.name
						),
					)
				),
				reference_doctype=self.doctype,
				reference_name=self.name,
			)
		except Exception:
			frappe.log_error(title="Online gift receipt not sent", message=frappe.get_traceback())
			return
		donation.db_set("receipt_sent", 1)

	def ask_for_review(self, charge, note: str) -> None:
		"""Set the gift aside with *note* and what was charged, and leave the admins a bell notice."""
		if charge:
			amount = fmt_money(charge.amount, currency=charge.currency)
			note = _("{0} Charged: {1}, payment {2}.").format(note, amount, charge.name)
		if (self.status, self.review_note) == ("Needs Review", note):
			return
		self.update({"status": "Needs Review", "review_note": note})
		self.save(ignore_permissions=True)
		staff = get_staff(self.missionary, ("Finance Manager", "Organization Admin"))
		for user in {*get_users_with_role("System Manager"), *staff}:
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"type": "Alert",
					"for_user": user,
					"subject": _("Check online gift {0}").format(self.name),
					"document_type": self.doctype,
					"document_name": self.name,
				}
			).insert(ignore_permissions=True)

	def start_review(self):
		"""Lock and read the gift, for an admin who settles its review."""
		frappe.db.get_value(self.doctype, self.name, "status", for_update=True)
		self.reload()
		self.check_permission("write")
		if self.status != "Needs Review":
			frappe.throw(_("Only a gift that needs review can be settled."))

	@frappe.whitelist(methods=["POST"])
	def record_what_was_charged(self) -> None:
		"""Record the newest charge as a Donation, whatever its amount. Sends the giver a receipt."""
		self.start_review()
		charge = get_charge(self)
		if not charge:
			frappe.throw(_("No completed payment was found for this gift."))
		if frappe.db.exists(DONATION, {"reference": charge.name}):
			frappe.throw(_("This payment is recorded already."))
		self.make_donation(charge)

	@frappe.whitelist(methods=["POST"])
	def close_review(self) -> None:
		"""Close the review without a new Donation, for example after a refund at the gateway."""
		self.start_review()
		charge = get_charge(self)
		self.update(
			{
				"status": "Paid" if self.donation else "Closed",
				"transaction_reference": charge.name if charge else self.transaction_reference,
			}
		)
		self.save()
