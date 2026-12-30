# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Prayer Alert: an urgent request sent at once to a prayer team, such as an arrest, an illness or an
evacuation.

Send goes to each member of the team: by email, and by SMS too when the alert asks for it and SMS Settings
has a gateway. Each message carries a link of its own. The link opens a page with an "I am praying" button,
so a mail scanner that opens links does not answer for the person; pressing it marks the person as praying
and logs a prayer on the alert's request. The alert belongs to its missionary
(missionsit.missionary_scope), and only someone who may change it sends or resolves it. A supporter is emailed
only with Email Consent, and each email to one carries the link that takes it back.
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.rate_limiter import rate_limit
from frappe.utils import escape_html, get_url, now_datetime

from missionsit.mit_correspondence.unsubscribe import csrf_input, get_unsubscribe_options

ALERT = "Mit Prayer Alert"
RECIPIENT = "Mit Prayer Alert Recipient"
TEAM = "Mit Prayer Team"
MEMBER = "Mit Prayer Team Member"
SUPPORTER = "Mit Contacts Supporter"
LOG = "Mit Prayer Log"
REQUEST = "Mit Prayer Request"
METHOD = "missionsit.mit_prayer_wall.doctype.mit_prayer_alert.mit_prayer_alert"


class MitPrayerAlert(Document):
	"""One urgent call to prayer."""

	def validate(self):
		if frappe.db.get_value(TEAM, self.prayer_team, "missionary") != self.missionary:
			frappe.throw(_("Choose a prayer team of the same missionary."))
		if (
			self.prayer_request
			and frappe.db.get_value(REQUEST, self.prayer_request, "missionary") != self.missionary
		):
			frappe.throw(_("Choose a prayer request of the same missionary."))
		before = self.get_doc_before_save()
		if before and before.status != self.status and not self.flags.status_change:
			frappe.throw(_("Use Send alert or Mark resolved to change the status."))
		self.keep_answers()

	def keep_answers(self) -> None:
		"""Count who is praying. People answer while the form is open, so it may lack the latest answers."""
		before = self.get_doc_before_save()
		answered = {row.name: row.praying_on for row in before.recipients if row.is_praying} if before else {}
		for row in self.recipients:
			if row.name in answered:
				row.is_praying, row.praying_on = 1, answered[row.name]
		self.praying_count = sum(1 for row in self.recipients if row.is_praying)

	def send(self) -> int:
		"""Send the alert to each member of the team, and return how many it reached."""
		if self.status != "Draft":
			frappe.throw(_("This alert has already been sent."))
		people = get_team_people(self.prayer_team)
		if not people:
			self._refuse_unreached()
		use_sms = self.send_by == "Email and SMS" and bool(
			frappe.db.get_single_value("SMS Settings", "sms_gateway_url")
		)
		for person in people:
			person["response_key"] = frappe.generate_hash(length=24)
			person["reached_by"] = self._reach(person, use_sms)
			self.append("recipients", person)
		self.status, self.sent_on = "Sent", now_datetime()
		self.sent_count = sum(1 for row in self.recipients if row.reached_by)
		if not self.sent_count:
			self._refuse_unreached()
		self.flags.status_change = True
		self.save()
		if self.send_by == "Email and SMS" and not use_sms:
			frappe.msgprint(_("SMS Settings has no gateway, so the alert went by email only."))
		return self.sent_count

	def _refuse_unreached(self) -> None:
		frappe.throw(
			_(
				"This alert reaches no one on the prayer team. A supporter needs an email address and Email Consent, or a mobile number and an SMS gateway."
			)
		)

	def _reach(self, person: dict, use_sms: bool) -> str:
		"""Send to one *person*, and return how they were reached: Email, SMS, both, or blank."""
		link = get_url(f"/api/method/{METHOD}.praying?key={person['response_key']}")
		reached = []
		if person.get("email"):
			frappe.sendmail(
				recipients=[person["email"]],
				subject=_("Urgent prayer: {0}").format(self.alert_title),
				message=self._email(person, link),
				reference_doctype=self.doctype,
				reference_name=self.name,
				**get_team_email_options(person),
			)
			reached.append("Email")
		if use_sms and person.get("mobile_no"):
			# Frappe's sender without its role check: the caller's right to the alert is checked already.
			from frappe.core.doctype.sms_settings.sms_settings import _send_sms

			try:
				_send_sms(
					[person["mobile_no"]], f"{self.alert_title}: {self.message} {link}", success_msg=False
				)
				reached.append("SMS")
			except Exception:
				frappe.log_error(
					title=_("Prayer alert SMS failed"), reference_doctype=self.doctype, defer_insert=True
				)
		return ", ".join(reached)

	def _email(self, person: dict, link: str) -> str:
		missionary = frappe.db.get_value("Mit Directory Missionaries", self.missionary, "missionary_name")
		return (
			f"<p>{escape_html(_('Dear {0},').format(person.get('recipient_name') or _('friend')))}</p>"
			f"<p><b>{escape_html(_('{0} asks for urgent prayer.').format(missionary))}</b></p>"
			f"<p>{escape_html(self.message)}</p>"
			f'<p><a href="{link}">{escape_html(_("I am praying"))}</a></p>'
		)

	def resolve(self, resolution: str | None = None) -> None:
		"""Close a sent alert, with how it was resolved."""
		if self.status != "Sent":
			frappe.throw(_("Only a sent alert can be resolved."))
		self.status, self.resolved_on = "Resolved", now_datetime()
		if resolution:
			self.resolution = resolution
		self.flags.status_change = True
		self.save()


def get_team_people(team: str) -> list[dict]:
	"""The members of *team* to reach, each once, with their email and mobile. A supporter marked Do Not
	Contact or of another missionary, and a disabled user, are left out. A supporter without Email Consent has
	no email here."""
	missionary = frappe.db.get_value(TEAM, team, "missionary")
	people, seen = [], set()
	for member in frappe.get_all(
		MEMBER, filters={"parenttype": TEAM, "parent": team}, fields=["supporter", "user"], order_by="idx"
	):
		person = _supporter(member.supporter, missionary) if member.supporter else _user(member.user)
		if not person or not (person["email"] or person["mobile_no"]):
			continue
		key = person["email"] or person["mobile_no"]
		if key not in seen:
			seen.add(key)
			people.append(person)
	return people


def get_team_to_email(team: str) -> list[dict]:
	"""The people of *team* who can be emailed. Refuses a team without any."""
	people = [person for person in get_team_people(team) if person["email"]]
	if not people:
		frappe.throw(
			_(
				"No one on the prayer team can get this email. A supporter needs an email address and Email Consent."
			)
		)
	return people


def get_team_email_options(person: dict) -> dict:
	"""The unsubscribe link in an email to *person* of a prayer team. Only a supporter has a consent to take
	back."""
	if not person.get("supporter"):
		return {}
	return get_unsubscribe_options(SUPPORTER, person["supporter"], person["email"])


def _supporter(name: str, missionary: str | None) -> dict | None:
	row = frappe.db.get_value(
		SUPPORTER,
		name,
		["full_name", "email", "consent_email", "mobile_no", "status", "missionary"],
		as_dict=True,
	)
	if not row or row.status == "Do Not Contact" or row.missionary != missionary:
		return None
	return {
		"recipient_name": row.full_name,
		"supporter": name,
		"email": row.email if row.consent_email else None,
		"mobile_no": row.mobile_no,
	}


def _user(name: str | None) -> dict | None:
	row = name and frappe.db.get_value(
		"User", name, ["full_name", "email", "mobile_no", "enabled"], as_dict=True
	)
	if not row or not row.enabled:
		return None
	return {"recipient_name": row.full_name, "user": name, "email": row.email, "mobile_no": row.mobile_no}


@frappe.whitelist(methods=["POST"])
def send_alert(name: str) -> int:
	"""Send the alert *name* to its prayer team, and return how many it reached. Changes data."""
	alert = frappe.get_doc(ALERT, name)
	alert.check_permission("write")
	return alert.send()


@frappe.whitelist(methods=["POST"])
def resolve_alert(name: str, resolution: str | None = None) -> None:
	"""Mark the alert *name* resolved, with how it was resolved. Changes data."""
	alert = frappe.get_doc(ALERT, name)
	alert.check_permission("write")
	alert.resolve(resolution)


def _recipient(key: str | None) -> dict | None:
	if not key:
		return None
	return frappe.db.get_value(
		RECIPIENT,
		{"response_key": key, "parenttype": ALERT},
		["name", "parent", "is_praying", "recipient_name", "supporter", "user"],
		as_dict=True,
	)


@frappe.whitelist(allow_guest=True, methods=["GET"])
@rate_limit(limit=60, seconds=60 * 60)
def praying(key: str | None = None) -> None:
	"""The page an alert's link opens: the alert, and a button to answer that you are praying. Reads only."""
	row = _recipient(key)
	if not row:
		return _page(_("Link not found"), _("This prayer alert link is not valid."), "red")
	alert = frappe.db.get_value(ALERT, row.parent, ["alert_title", "message"], as_dict=True)
	if row.is_praying:
		return _page(alert.alert_title, _("Thank you. You are already praying for this."), "green")
	button = (
		f'<form method="post" action="/api/method/{METHOD}.confirm_praying">'
		f'<input type="hidden" name="key" value="{escape_html(key)}">'
		f"{csrf_input()}"
		f'<p>{escape_html(alert.message)}</p>'
		f'<button type="submit" class="btn btn-primary">{escape_html(_("I am praying"))}</button></form>'
	)
	return _page(alert.alert_title, button, "orange")


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=30, seconds=60 * 60)
def confirm_praying(key: str | None = None) -> None:
	"""Mark the person whose link carries *key* as praying, and log a prayer on the alert's request. Changes
	data."""
	row = _recipient(key)
	if not row:
		return _page(_("Link not found"), _("This prayer alert link is not valid."), "red")
	if not row.is_praying:
		frappe.db.set_value(RECIPIENT, row.name, {"is_praying": 1, "praying_on": now_datetime()})
		count = frappe.db.count(RECIPIENT, {"parenttype": ALERT, "parent": row.parent, "is_praying": 1})
		frappe.db.set_value(ALERT, row.parent, "praying_count", count, update_modified=False)
		request = frappe.db.get_value(ALERT, row.parent, "prayer_request")
		if request:
			frappe.get_doc(
				{
					"doctype": LOG,
					"prayer_request": request,
					"source": "Prayer Alert",
					"prayed_by_name": row.recipient_name,
					"supporter": row.supporter,
					"user": row.user,
				}
			).insert(ignore_permissions=True)
	return _page(_("Thank you for praying"), _("The missionary will see that you are praying."), "green")


def _page(title: str, html: str, color: str) -> None:
	frappe.respond_as_web_page(title, html, indicator_color=color, fullpage=False)
