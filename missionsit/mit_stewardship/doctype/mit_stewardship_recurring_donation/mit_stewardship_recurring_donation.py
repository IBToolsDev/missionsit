# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Recurring Donation: a scheduled gift that repeats on a frequency.

One with a Stripe account came in on a gift page: Stripe charges the card, and the site only follows
(missionsit.mit_stewardship.online_giving). The others move on by themselves from date to date.
"""

import frappe
from frappe.model.document import Document
from frappe.utils import add_months, flt, get_last_day, getdate, today

from missionsit.mit_configs.settings import ModuleSettings
from missionsit.mit_stewardship.doctype.mit_stewardship_fund.mit_stewardship_fund import fill_fund
from missionsit.mit_stewardship.online_giving import change_subscription

SETTINGS = ModuleSettings("Mit Configs Stewardship Settings")


FREQUENCY_TO_MONTHS = {"Monthly": 1, "Quarterly": 3, "Annual": 12}
# What Stripe says about a gift by card. Read-only on the form, and the API may not change it either.
FROM_STRIPE = (
	"stripe_account",
	"last_payment_on",
	"gateway_subscription_id",
	"amount",
	"currency",
	"frequency",
)


class MitStewardshipRecurringDonation(Document):
	"""A scheduled gift that repeats on a frequency."""

	def validate(self):
		self._keep_what_stripe_says()
		if flt(self.amount) <= 0:
			frappe.throw(frappe._("Recurring donation amount must be greater than zero."))
		self._sync_missionary_from_supporter()
		fill_fund(self)
		if not self.next_payment_date:
			self.next_payment_date = self.start_date

	def before_save(self):
		if self.stripe_account and self.has_value_changed("status") and not self.flags.from_stripe:
			change_subscription(self)

	def on_trash(self):
		if self.stripe_account and self.status in ("Active", "Paused"):
			frappe.throw(
				frappe._("Set this gift to Cancelled first, so that Stripe stops charging the giver's card.")
			)

	def _keep_what_stripe_says(self):
		"""Only the site itself makes a gift by card, and what Stripe said about it stays."""
		if self.flags.from_stripe:
			return
		before = self.get_doc_before_save()
		if before and before.stripe_account:
			self.update({field: before.get(field) for field in FROM_STRIPE})
		else:
			self.stripe_account = self.last_payment_on = None

	def _sync_missionary_from_supporter(self):
		"""Set missionary from the supporter record when not already set."""
		if not self.missionary and self.supporter:
			self.missionary = frappe.db.get_value("Mit Contacts Supporter", self.supporter, "missionary")

	def advance_next_payment(self):
		"""Advance *next_payment_date* by one period and store it. After a short month the gift goes back to
		the day that it started on. Only the date is stored, so an older gift that could not be saved now,
		such as one with an amount of 0, does not stop the daily job for the others."""
		if self.status != "Active":
			return
		months = FREQUENCY_TO_MONTHS.get(self.frequency, 1)
		base = getdate(self.next_payment_date or today())
		following = getdate(add_months(base, months))
		start_day = getdate(self.start_date).day
		if base == get_last_day(base) and start_day > base.day:
			following = following.replace(day=min(start_day, get_last_day(following).day))
		self.db_set("next_payment_date", following)


def advance_due_recurring_donations():
	"""Scheduled daily job: nudge Recurring Donations whose next_payment_date has passed, unless the
	Stewardship settings turn it off. A gift by card gets its date from Stripe."""
	if not SETTINGS.advance_recurring:
		return
	due = frappe.get_all(
		"Mit Stewardship Recurring Donation",
		filters={
			"status": "Active",
			"next_payment_date": ["<=", today()],
			"stripe_account": ["is", "not set"],
		},
		pluck="name",
	)
	for name in due:
		doc = frappe.get_doc("Mit Stewardship Recurring Donation", name)
		doc.advance_next_payment()
