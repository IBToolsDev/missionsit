# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Unsubscribe: the link in a missionary's emails that stops them.

The link is signed, so it needs no login. Opening it only shows a page with a button, because mail scanners
open every link; the button makes the change, and so does the unsubscribe button of a mail program. A link
stops one kind of email to its reader's address: what Email Consent allows (the missionary's campaigns and
the emails to their prayer team), their prayer reminders, or the updates of one trip. The same page turns them
on again.
"""

import hmac

import frappe
from frappe import _
from frappe.utils import escape_html, get_url, now, today
from frappe.utils.verified_command import get_signed_params

from missionsit.mit_web_app.doctype.mit_web_app_subscription.mit_web_app_subscription import OPEN

SUPPORTER = "Mit Contacts Supporter"
COMMITMENT = "Mit Prayer Commitment"
PARTNER = "Mit Trips Prayer Partner"
PARTICIPANT = "Mit Trips Participant"
SUBSCRIPTION = "Mit Web App Subscription"
METHOD = "/api/method/missionsit.mit_correspondence.unsubscribe.unsubscribe"
HEADERS = ("List-Unsubscribe", "List-Unsubscribe-Post")
# The record that each kind of email goes to, and its field that says whether to send it.
SWITCHES = {SUPPORTER: "consent_email", COMMITMENT: "send_reminder", PARTNER: "send_updates"}


def stop_emails(supporter: str) -> None:
	"""Take *supporter* off their missionary's emails: no email consent and no open subscription."""
	frappe.db.set_value(SUPPORTER, supporter, {"consent_email": 0, "consent_email_date": None})
	for name in frappe.get_all(
		SUBSCRIPTION, filters={"supporter": supporter, "status": ["in", OPEN]}, pluck="name"
	):
		frappe.get_doc(SUBSCRIPTION, name).unsubscribe()


def resume_emails(supporter: str) -> None:
	"""Put *supporter* back on their missionary's emails, and on the web app's list if they had confirmed. A
	newer signup of theirs takes the place of the old one."""
	frappe.db.set_value(SUPPORTER, supporter, {"consent_email": 1, "consent_email_date": today()})
	left = frappe.get_all(
		SUBSCRIPTION,
		filters={"supporter": supporter, "status": "Unsubscribed", "confirmed_on": ["is", "set"]},
		order_by="unsubscribed_on desc",
		pluck="name",
		limit=1,
	)
	if not left:
		return
	subscription = frappe.get_doc(SUBSCRIPTION, left[0])
	signed_up_again = {
		"missionary": subscription.missionary,
		"email": subscription.email,
		"status": ["in", OPEN],
	}
	if not frappe.db.exists(SUBSCRIPTION, signed_up_again):
		subscription.confirm()


def get_unsubscribe_options(doctype: str, name: str, email: str) -> dict:
	"""The arguments that make frappe.sendmail put the link in an email to *email*, which goes out because of
	the record *name*: under the text, and in the headers that mail programs show a button for."""
	record = {"doctype": doctype, "name": name}
	url = get_url(f"{METHOD}?{get_signed_params({'email': email, **record})}")
	return {
		"unsubscribe_message": _("Unsubscribe"),
		"unsubscribe_method": METHOD,
		"unsubscribe_params": record,
		"email_headers": dict(zip(HEADERS, (f"<{url}>", "List-Unsubscribe=One-Click"), strict=True)),
	}


def name_list_headers(email) -> None:
	"""Take off the "X-" that Frappe puts before the headers an app adds, so that mail programs know these."""
	for header in HEADERS:
		if value := email.msg_root.get(f"X-{header}"):
			del email.msg_root[f"X-{header}"]
			email.set_header(header, value)


@frappe.whitelist(allow_guest=True, methods=["GET", "POST"])
def unsubscribe(email: str = "", doctype: str = "", name: str = "", again: int = 0) -> None:
	"""The page that the link opens: whether its reader gets these emails, and a button to change it. Only a
	POST changes data."""
	if not _is_signed(email, doctype, name):
		text = _("This link is not valid. Open the link in the email again.")
		return _page(_("Link not found"), text, 404)
	names = _get_records(email, doctype, name)
	if not names:
		return _page(_("Unsubscribe"), _("You are not on this list any more."))
	if frappe.request.method == "POST":
		_switch(doctype, names, email, bool(again))
	return _page(_get_title(doctype, names[0]), _get_choice(doctype, names, email))


def _is_signed(email: str, doctype: str, name: str) -> bool:
	"""True when the site itself made this link. Only these three count, so a link that a mail program added
	something to still works."""
	signed = get_signed_params({"email": email, "doctype": doctype, "name": name})
	given = frappe.form_dict.get("_signature") or ""
	return doctype in SWITCHES and hmac.compare_digest(signed.rpartition("=")[2].encode(), given.encode())


def _get_records(email: str, doctype: str, name: str) -> list[str]:
	"""The record of the link, and those that send the same emails to the same address, as for a couple."""
	if not frappe.db.exists(doctype, name):
		return []
	if doctype == PARTNER:
		trip = frappe.db.get_value(PARTICIPANT, frappe.db.get_value(PARTNER, name, "parent"), "trip")
		team = frappe.get_all(PARTICIPANT, filters={"trip": trip}, pluck="name")
		same = {"parenttype": PARTICIPANT, "parent": ["in", team]}
	else:
		same = {"missionary": frappe.db.get_value(doctype, name, "missionary")}
	others = frappe.get_all(doctype, filters={**same, "email": email, "name": ["!=", name]}, pluck="name")
	return [name, *others]


def _switch(doctype: str, names: list[str], email: str, on: bool) -> None:
	"""Turn these emails on or off, and say so in the activity of the record, for the missionary."""
	note = escape_html(f"{_get_title(doctype, names[0])}: {_get_text(email, on)}")
	for name in names:
		if bool(frappe.db.get_value(doctype, name, SWITCHES[doctype])) == on:
			continue
		if doctype == SUPPORTER:
			resume_emails(name) if on else stop_emails(name)
		else:
			frappe.db.set_value(doctype, name, SWITCHES[doctype], int(on))
		page = (doctype, name)
		if doctype == PARTNER:
			page = (PARTICIPANT, frappe.db.get_value(PARTNER, name, "parent"))
			# A form of this team member that is open now would put the old choice back.
			frappe.db.set_value(*page, "modified", now())
		frappe.get_doc(*page).add_comment("Info", note)


def _get_title(doctype: str, name: str) -> str:
	if doctype == PARTNER:
		trip = frappe.db.get_value(PARTICIPANT, frappe.db.get_value(PARTNER, name, "parent"), "trip")
		return _("Updates from the trip {0}").format(frappe.db.get_value("Mit Trips", trip, "trip_name"))
	missionary = frappe.db.get_value(doctype, name, "missionary")
	person = frappe.db.get_value("Mit Directory Missionaries", missionary, "missionary_name")
	return (
		_("Letters and prayer team emails from {0}")
		if doctype == SUPPORTER
		else _("Reminders to pray for {0}")
	).format(person)


def _get_text(email: str, is_on: bool) -> str:
	return (_("{0} gets these emails.") if is_on else _("{0} gets no more of these emails.")).format(email)


def _get_choice(doctype: str, names: list[str], email: str) -> str:
	"""Whether *email* gets these emails, in words, over the button that changes it."""
	is_on = any(frappe.get_all(doctype, filters={"name": ["in", names]}, pluck=SWITCHES[doctype]))
	again = "" if is_on else '<input type="hidden" name="again" value="1">'
	look, label = ("btn-primary", _("Unsubscribe")) if is_on else ("btn-default", _("Get them again"))
	return (
		f"<p>{escape_html(_get_text(email, is_on))}</p>"
		f'<form method="post">{csrf_input()}{again}'
		f'<button type="submit" class="btn {look}">{escape_html(label)}</button></form>'
	)


def csrf_input() -> str:
	"""The CSRF token for a signed-in person, whose POST Frappe refuses without it; blank for a guest."""
	if frappe.session.user == "Guest":
		return ""
	token = frappe.sessions.get_csrf_token()
	# The token has to be stored now: this is a GET, and the form posts with it (as missionsit/www/missions.py).
	frappe.db.commit()
	return f'<input type="hidden" name="csrf_token" value="{escape_html(token)}">'


def _page(title: str, html: str, http_status_code: int | None = None) -> None:
	"""A page without Frappe's Home button, which would stand out more than ours."""
	frappe.respond_as_web_page(
		escape_html(title), html, http_status_code=http_status_code, primary_action=None
	)
