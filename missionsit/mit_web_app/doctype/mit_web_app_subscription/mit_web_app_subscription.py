# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Subscription: a visitor who asked for a missionary's updates from the web app.

It starts Pending, until the visitor confirms it from the email sent to them. Once confirmed, the visitor
becomes one of the missionary's supporters, matched by email, with Email Consent, and joins their "Web App
Subscribers" mailing list, so the letters and campaigns sent to that list reach them. Unsubscribing takes the
consent back and takes them off the list, and keeps the supporter. A blocked sender cannot sign up.
"""

import frappe
from frappe import _
from frappe.model.document import Document

from missionsit.mit_web_app.doctype.mit_web_app_blocked_sender.mit_web_app_blocked_sender import is_blocked

SUPPORTER = "Mit Contacts Supporter"
LIST = "Mit Correspondence Mailing List"
# The mailing list that confirmed subscribers join. A record name, so it stays in English.
LIST_NAME = "Web App Subscribers"
OPEN = ("Pending", "Confirmed")


class MitWebAppSubscription(Document):
	"""A visitor who asked for a missionary's updates."""

	def before_insert(self):
		if is_blocked(self.email):
			frappe.throw(_("This email address cannot sign up for updates."))
		self.subscription_key = frappe.generate_hash(length=24)

	def validate(self):
		self.email = (self.email or "").strip().lower()
		if self.status in OPEN and frappe.db.exists(
			self.doctype,
			{
				"missionary": self.missionary,
				"email": self.email,
				"status": ["in", OPEN],
				"name": ["!=", self.name],
			},
		):
			frappe.throw(_("{0} already gets these updates.").format(self.email))
		now = frappe.utils.now_datetime()
		if self.status == "Confirmed":
			self.confirmed_on = self.confirmed_on or now
			# They signed up again, so the next time they stop counts.
			self.unsubscribed_on = None
		if self.status == "Unsubscribed" and not self.unsubscribed_on:
			self.unsubscribed_on = now

	def on_update(self):
		if self.status == "Confirmed" and not self.mailing_list:
			self.join_list()
		elif self.status == "Unsubscribed" and self.has_value_changed("status"):
			if self.mailing_list:
				self.leave_list()
			self.take_back_consent()

	def on_trash(self):
		if self.mailing_list:
			self.leave_list()

	@property
	def missionary_name(self) -> str:
		return frappe.db.get_value("Mit Directory Missionaries", self.missionary, "missionary_name")

	def email_link(self) -> None:
		"""Email the visitor the page that confirms the signup, or that stops the updates they get already. The
		email does not repeat the name that was typed, because anyone can type anything there."""
		if self.status == "Confirmed":
			subject = _("You get updates from {0}")
			text = _(
				"Someone signed up this address for updates from {0}. You get them already, so there is nothing to do."
			)
			label = _("Stop or keep these updates")
		else:
			subject = _("Confirm that you want updates from {0}")
			text = _(
				"Someone signed up this address for updates from {0}. If it was you, confirm it on this page. If not, do nothing, and you get no updates."
			)
			label = _("Confirm the signup")
		url = frappe.utils.get_url(f"/missions/updates?key={self.subscription_key}")
		try:
			frappe.sendmail(
				recipients=[self.email],
				subject=subject.format(self.missionary_name),
				message=f"<p>{frappe.utils.escape_html(text.format(self.missionary_name))}</p>"
				f'<p><a class="btn btn-primary" href="{url}">{label}</a></p><p>{url}</p>',
				reference_doctype=self.doctype,
				reference_name=self.name,
				add_unsubscribe_link=0,
			)
		except frappe.OutgoingEmailError:
			frappe.clear_last_message()
			frappe.throw(_("We cannot send emails right now, so we cannot sign you up. Try again later."))

	def confirm(self) -> None:
		"""Confirm the subscription, from the link in its email."""
		self.status = "Confirmed"
		self.save(ignore_permissions=True)

	def unsubscribe(self) -> None:
		self.status = "Unsubscribed"
		self.save(ignore_permissions=True)

	def join_list(self) -> None:
		"""Add the visitor, as a supporter, to the missionary's Web App Subscribers list."""
		supporter = self.supporter or self.find_or_make_supporter()
		self.set_email_consent(supporter, True)
		mailing_list = frappe.db.get_value(LIST, {"missionary": self.missionary, "list_name": LIST_NAME})
		doc = frappe.get_doc(LIST, mailing_list) if mailing_list else frappe.new_doc(LIST)
		if doc.is_new():
			doc.update({"list_name": LIST_NAME, "missionary": self.missionary, "is_active": 1})
		if supporter not in {row.supporter for row in doc.members}:
			doc.append("members", {"supporter": supporter, "added_on": frappe.utils.today()})
		doc.save(ignore_permissions=True)
		self.db_set({"supporter": supporter, "mailing_list": doc.name})

	def leave_list(self) -> None:
		if frappe.db.exists(LIST, self.mailing_list):
			doc = frappe.get_doc(LIST, self.mailing_list)
			doc.members = [row for row in doc.members if row.supporter != self.supporter]
			doc.save(ignore_permissions=True)
		self.db_set("mailing_list", None)

	def set_email_consent(self, supporter: str, consent: bool) -> None:
		"""Email Consent on *supporter*, for campaigns and prayer team emails, with the date it was given."""
		doc = frappe.get_doc(SUPPORTER, supporter)
		if bool(doc.consent_email) != consent:
			doc.update({"consent_email": int(consent), "consent_email_date": None})
			doc.save(ignore_permissions=True)

	def take_back_consent(self) -> None:
		"""No campaign or prayer team email goes to this address: not for the supporter, and not for another one
		who shares it."""
		for name in frappe.get_all(
			SUPPORTER,
			filters={"missionary": self.missionary, "consent_email": 1},
			or_filters={"name": self.supporter or "", "email": self.email},
			pluck="name",
		):
			self.set_email_consent(name, False)

	def find_or_make_supporter(self) -> str:
		"""The missionary's supporter with this email, made from the subscription when there is none."""
		found = frappe.db.get_value(SUPPORTER, {"missionary": self.missionary, "email": self.email})
		if found:
			return found
		first, _space, last = self.full_name.strip().partition(" ")
		doc = frappe.get_doc(
			{
				"doctype": SUPPORTER,
				"missionary": self.missionary,
				"full_name": self.full_name.strip(),
				"first_name": first,
				"last_name": last,
				"email": self.email,
				"media_preference": "Email",
			}
		)
		doc.insert(ignore_permissions=True)
		return doc.name
