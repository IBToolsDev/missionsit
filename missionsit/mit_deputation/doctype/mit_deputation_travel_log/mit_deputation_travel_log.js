// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.ui.form.on("Mit Deputation Travel Log", {
	onload: setOwnMissionary,
	miles: workOutMileage,
	mileage_rate: workOutMileage,
	expense_type: workOutMileage,
});

// A mileage entry's amount is the miles times the rate; the server works it out the same way.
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
