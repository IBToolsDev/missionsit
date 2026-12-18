// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Deputation Log: the Type shows the Contact tab or the Travel tab. A meeting request fills in the church
// and who was spoken to; a mileage entry works out its amount, as the server does.

frappe.ui.form.on("Mit Deputation Log", {
	onload: setOwnMissionary,
	meeting_request(frm) {
		if (!frm.doc.meeting_request || frm.doc.church) return;
		frappe.db
			.get_value("Mit Deputation Meeting Request", frm.doc.meeting_request, ["church", "contact_name", "contact_role"])
			.then(({ message }) => {
				if (!message) return;
				frm.set_value("church", message.church);
				if (!frm.doc.contact_name) frm.set_value("contact_name", message.contact_name);
				if (!frm.doc.contact_role) frm.set_value("contact_role", message.contact_role);
			});
	},
	miles: workOutMileage,
	mileage_rate: workOutMileage,
	expense_type: workOutMileage,
});

// A mileage entry's amount is the miles times the rate.
function workOutMileage(frm) {
	if (frm.doc.expense_type !== "Mileage" || !frm.doc.miles || !frm.doc.mileage_rate) return;
	frm.set_value("amount", Math.round(frm.doc.miles * frm.doc.mileage_rate * 100) / 100);
}

// A new record is the signed-in missionary's own; the server fills it in too.
function setOwnMissionary(frm) {
	if (!frm.is_new() || frm.doc.missionary) return;
	frappe.db
		.get_value("Mit Directory Missionaries", { user: frappe.session.user }, "name")
		.then(({ message }) => message?.name && frm.set_value("missionary", message.name));
}
