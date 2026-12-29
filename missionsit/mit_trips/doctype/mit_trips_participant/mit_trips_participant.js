// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Trip Participant: a line at the top that says where they stand with the trip's payment schedule.
// The figures come from get_payment_progress in mit_trips_participant.py, on load.
// A prayer partner's supporter fills in their name and email.

const TONE = { Paid: "green", "On Track": "blue", Behind: "red" };

frappe.ui.form.on("Mit Trips Participant", {
	refresh(frm) {
		const { payment, left_out } = frm.doc.__onload || {};
		if (!payment?.status) {
			frm.set_intro(left_out, "orange");
			return;
		}
		const money = (value) => format_currency(value, payment.currency || frappe.boot.sysdefaults.currency);
		let text;
		if (payment.status === "Paid") {
			text = __("Paid in full: {0} raised.", [money(payment.raised)]);
		} else if (payment.status === "Behind") {
			text = __("Behind by {0}: {1} was due by today, and {2} is raised.", [
				money(payment.short),
				money(payment.due),
				money(payment.raised),
			]);
		} else {
			text = __("On track. Next: {0} of {1} by {2}.", [
				payment.next_label,
				money(payment.next_amount),
				frappe.datetime.str_to_user(payment.next_date),
			]);
		}
		if (left_out) text += ` ${left_out}`;
		frm.dashboard.set_headline_alert(
			`<div class="indicator ${TONE[payment.status]}">${frappe.utils.escape_html(text)}</div>`,
		);
	},
});

frappe.ui.form.on("Mit Trips Prayer Partner", {
	supporter(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.supporter) return;
		frappe.db.get_value("Mit Contacts Supporter", row.supporter, ["full_name", "email"]).then(({ message }) => {
			if (!message) return;
			if (!row.partner_name) frappe.model.set_value(cdt, cdn, "partner_name", message.full_name);
			if (!row.email) frappe.model.set_value(cdt, cdn, "email", message.email);
		});
	},
});
