# This source code is freely given for the sake of the gospel (Matthew 10:8)
# and is licensed under MIT No Attribution (MIT-0).

"""Trip Prayer Partner: someone who prays for one team member during a trip, a row on the participant.

A partner is a supporter, or a name and an email for someone who is not one yet. Partners with Send Trip
Updates on get each Trip Update by email when it is marked Sent, once (send_update_to_partners), and a
thank-you with the trip's report when the report is marked Final (thank_partners). The participant's
validate fills each row's name and email from its supporter (fill_partner_rows).
"""

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import escape_html

from missionsit.mit_configs.editor import renderer
from missionsit.mit_correspondence.unsubscribe import get_unsubscribe_options
from missionsit.pictures import publish_pictures

PARTNER = "Mit Trips Prayer Partner"
SUPPORTER = "Mit Contacts Supporter"
PARTICIPANT = "Mit Trips Participant"


class MitTripsPrayerPartner(Document):
	"""Someone who prays for one team member during a trip."""


def fill_partner_rows(participant) -> None:
	"""Fill each of *participant*'s prayer partners' name and email from their supporter, and check them."""
	rows = participant.get("prayer_partners") or []
	supporters = {
		s.name: s
		for s in frappe.get_all(
			SUPPORTER,
			filters={"name": ["in", [r.supporter for r in rows if r.supporter] or [""]]},
			fields=["name", "full_name", "email"],
		)
	}
	for row in rows:
		found = supporters.get(row.supporter)
		if found:
			row.partner_name = row.partner_name or found.full_name
			row.email = row.email or found.email
		if not row.partner_name:
			frappe.throw(_("Row {0} of Prayer Partners: choose a supporter or type a name.").format(row.idx))
		if row.email:
			frappe.utils.validate_email_address(row.email, throw=True)


def get_partners_to_email(trip: str) -> list:
	"""*trip*'s prayer partners who want updates and have an email, each once, not marked Do Not Contact."""
	partner, participant = frappe.qb.DocType(PARTNER), frappe.qb.DocType(PARTICIPANT)
	partners = (
		frappe.qb.from_(partner)
		.join(participant)
		.on(partner.parent == participant.name)
		.select(partner.name, partner.partner_name, partner.email, partner.supporter, partner.thanked_on)
		.where(
			(participant.trip == trip)
			& (participant.status != "Dropped")
			& (partner.parenttype == PARTICIPANT)
			& (partner.send_updates == 1)
			& (partner.email.isnotnull())
			& (partner.email != "")
		)
		.orderby(participant.full_name, partner.idx)
		.run(as_dict=True)
	)
	blocked = set(
		frappe.get_all(
			SUPPORTER,
			filters={
				"name": ["in", [p.supporter for p in partners if p.supporter] or [""]],
				"status": "Do Not Contact",
			},
			pluck="name",
		)
	)
	seen, found = set(), []
	for partner in partners:
		if partner.supporter in blocked or partner.email.lower() in seen:
			continue
		seen.add(partner.email.lower())
		found.append(partner)
	return found


def send_update_to_partners(update) -> int:
	"""Email *update* to its trip's prayer partners. Returns how many it went to."""
	sent = 0
	fields = renderer.get_config(update.doctype)["merge_fields"]
	for partner in get_partners_to_email(update.trip):
		name = partner.partner_name or ""
		names = {"first_name": name.split(" ")[0], "full_name": name}
		message = renderer.render(update, "email", fragment=True, merge=names)
		if _send(partner, renderer.apply_text_merge(update.title, names, fields), message, update):
			sent += 1
	return sent


def thank_partners(report) -> int:
	"""Thank each of the trip's prayer partners not thanked yet, with what the trip did. Returns how many."""
	trip_name = frappe.db.get_value("Mit Trips", report.trip, "trip_name") or report.trip
	figures = "".join(
		f"<li>{row.value} {escape_html(_(row.measure))}</li>" for row in report.get("figures") or []
	)
	partners = [partner for partner in get_partners_to_email(report.trip) if not partner.thanked_on]
	if partners:
		publish_pictures(report, only="summary")
	sent = 0
	for partner in partners:
		message = (
			f"<p>{escape_html(_('Dear {0},').format(partner.partner_name or ''))}</p>"
			f"<p>{escape_html(_('Thank you for praying for {0}. Here is what God did.').format(trip_name))}</p>"
			+ (f"<ul>{figures}</ul>" if figures else "")
			+ (report.summary or "")
		)
		if _send(partner, _("Thank you for praying: {0}").format(trip_name), message, report):
			frappe.db.set_value(
				PARTNER, partner.name, "thanked_on", frappe.utils.today(), update_modified=False
			)
			sent += 1
	return sent


def _send(partner, subject: str, message: str, reference) -> bool:
	try:
		frappe.sendmail(
			recipients=[partner.email],
			subject=subject,
			message=message,
			reference_doctype=reference.doctype,
			reference_name=reference.name,
			**get_unsubscribe_options(PARTNER, partner.name, partner.email),
		)
	except Exception:
		frappe.log_error(title=_("Prayer partner email not sent"), reference_doctype=PARTNER)
		return False
	return True
