# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Prayer Alert: an urgent request sent at once to a prayer team, such as an arrest, an illness or an
evacuation.

Send goes to each member of the team: by email, and by SMS too when the alert asks for it and SMS Settings
has a gateway. A supporter is emailed only with Email Consent. The texts go out in the background, and the
alert records each one as it goes. Each message carries a link of its own. The link opens a page with an
"I am praying" button, so a mail scanner that opens links does not answer for the person; pressing it marks
the person as praying and logs a prayer on the alert's request. The alert belongs to its missionary
(missionsit.missionary_scope), and only someone who may change it sends or resolves it.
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
		"""Count who is praying. People answer and texts go out while the form is open, so it may lack the
		latest of both."""
		before = self.get_doc_before_save()
		stored = {row.name: row for row in before.recipients} if before else {}
		for row in self.recipients:
			if kept := stored.get(row.name):
				row.reached_by = kept.reached_by
				if kept.is_praying:
					row.is_praying, row.praying_on = 1, kept.praying_on
		if before and before.status != "Draft":
			self.sent_count = before.sent_count
		self.praying_count = sum(1 for row in self.recipients if row.is_praying)

	def send(self) -> int:
		"""Send the alert to each member of the team, and return how many it reached."""
		if self.status != "Draft":
			frappe.throw(_("This alert has already been sent."))
		use_sms = self.send_by == "Email and SMS" and bool(
			frappe.db.get_single_value("SMS Settings", "sms_gateway_url")
		)
		people = get_reachable_people(self.prayer_team, use_sms)
		for person in people:
			person["response_key"] = frappe.generate_hash(length=24)
			person["reached_by"] = self._send_email(person)
			self.append("recipients", person)
		self.sent_count = sum(1 for row in self.recipients if row.reached_by)
		texts = use_sms and any(person.get("mobile_no") for person in people)
		if not self.sent_count and not texts:
			frappe.throw(_("The alert could not be sent to anyone. See the Error Log."))
		self.status, self.sent_on = "Sent", now_datetime()
		self.flags.status_change = True
		self.save()
		if texts:
			frappe.enqueue(f"{METHOD}.send_texts", queue="long", enqueue_after_commit=True, name=self.name)
		if self.send_by == "Email and SMS" and not use_sms:
			frappe.msgprint(_("SMS Settings has no gateway, so the alert went by email only."))
		return sum(1 for row in self.recipients if row.reached_by or (use_sms and row.mobile_no))

	def _send_email(self, person: dict) -> str:
		"""Email one *person*, and return "Email", or blank when they have no address."""
		if not person.get("email"):
			return ""
		frappe.sendmail(
			recipients=[person["email"]],
			subject=_("Urgent prayer: {0}").format(self.alert_title),
			message=self._email(person, _answer_link(person["response_key"])),
			reference_doctype=self.doctype,
			reference_name=self.name,
			**get_link_options(person),
		)
		return "Email"

	def send_texts(self) -> None:
		"""Text each person with a mobile number, then record who got it and who did not."""
		# Frappe's sender without its role check: the sender's right to the alert is checked already.
		from frappe.core.doctype.sms_settings.sms_settings import _send_sms

		failed = []
		for row in self.recipients:
			if not row.mobile_no or "SMS" in (row.reached_by or ""):
				continue
			text = f"{self.alert_title}: {self.message} {_answer_link(row.response_key)}"
			try:
				_send_sms([row.mobile_no], text, success_msg=False)
			except Exception:
				frappe.log_error(title=_("Prayer alert SMS failed"), reference_doctype=self.doctype)
				failed.append(row.recipient_name)
			else:
				reached_by = ", ".join(filter(None, (row.reached_by, "SMS")))
				row.db_set("reached_by", reached_by, update_modified=False)
			# A text cannot be called back, and its reader may answer while the others go out.
			frappe.db.commit()
		self.record_texts(failed)

	def record_texts(self, failed: list[str]) -> None:
		"""Count who was reached and say which texts *failed*. An alert that reached nobody is a draft again,
		so that it can be sent once more. It may have been changed or resolved while the texts went out."""
		self.reload()
		self.db_set("sent_count", sum(1 for row in self.recipients if row.reached_by))
		if not self.sent_count and self.status == "Sent":
			self.update({"status": "Draft", "sent_on": None, "recipients": []})
			self.flags.status_change = True
			self.save(ignore_permissions=True)
			message = _("The alert could not be sent to anyone. See the Error Log.")
		elif failed:
			message = _("The SMS to {0} failed. See the Error Log.").format(escape_html(", ".join(failed)))
		else:
			message = None
		if message:
			self.add_comment("Info", message)
			frappe.publish_realtime("msgprint", message, user=frappe.session.user, after_commit=True)
		self.notify_update()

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


def send_texts(name: str) -> None:
	"""The background job that texts the alert *name* to its prayer team."""
	frappe.get_doc(ALERT, name).send_texts()


def _answer_link(key: str) -> str:
	return get_url(f"/api/method/{METHOD}.praying?key={key}")


def get_reachable_people(team: str, use_sms: bool = False) -> list[dict]:
	"""The people of *team* to send to, by email, or also by SMS. Says who cannot get it, and stops when
	nobody can, so that nothing is marked Sent that reached no one."""
	people = get_team_people(team, use_sms)
	found = [person for person in people if person["email"] or (use_sms and person["mobile_no"])]
	if not found:
		frappe.throw(
			_(
				"No one on the prayer team can get it: each needs an email address, and a supporter also Email Consent."
			)
		)
	if missed := [person["recipient_name"] for person in people if person not in found]:
		frappe.msgprint(
			_("Not sent to {0}: no email address, or no Email Consent.").format(", ".join(missed))
		)
	return found


def get_team_people(team: str, use_sms: bool = False) -> list[dict]:
	"""The members of *team*, with the email and mobile to use. An address that a couple shares gets one
	message, so the second of them is left out, or gets only what goes to an address of their own. A supporter
	without Email Consent has no email here. A supporter marked Do Not Contact or of another missionary, and a
	disabled user, are left out."""
	fields = ("email", "mobile_no") if use_sms else ("email",)
	missionary = frappe.db.get_value(TEAM, team, "missionary")
	people, seen = [], set()
	for member in frappe.get_all(
		MEMBER, filters={"parenttype": TEAM, "parent": team}, fields=["supporter", "user"], order_by="idx"
	):
		person = _supporter(member.supporter, missionary) if member.supporter else _user(member.user)
		if not person:
			continue
		own = {person[field] for field in fields if person[field]} or {person["recipient_name"]}
		if new := own - seen:
			seen |= new
			person.update({field: person[field] if person[field] in new else None for field in fields})
			people.append(person)
	return people


def get_link_options(person: dict) -> dict:
	"""The unsubscribe link in an email to *person*, a supporter on the team. It stops what Email Consent allows;
	a user of the site has no such choice."""
	if not person.get("supporter"):
		return {}
	return get_unsubscribe_options(SUPPORTER, person["supporter"], person["email"])


def _supporter(name: str, missionary: str | None) -> dict | None:
	row = frappe.db.get_value(
		SUPPORTER,
		name,
		["full_name", "email", "mobile_no", "status", "missionary", "consent_email"],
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
# A church's Wi-Fi is one address for everyone on it, and no one can guess a link's key at this rate.
@rate_limit(limit=300, seconds=60 * 60)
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
@rate_limit(limit=300, seconds=60 * 60)
def confirm_praying(key: str | None = None) -> None:
	"""Mark the person whose link carries *key* as praying, and log a prayer on the alert's request. Changes
	data."""
	row = _recipient(key)
	if not row:
		return _page(_("Link not found"), _("This prayer alert link is not valid."), "red")
	# Two quick taps arrive together. The row lock makes the second one wait and read the first one's answer.
	if not frappe.db.get_value(RECIPIENT, row.name, "is_praying", for_update=True):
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
