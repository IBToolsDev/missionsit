// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.ui.form.on("Mit Deputation Missions Conference", {
	onload: setOwnMissionary,
});

// A new record is the signed-in missionary's own; the server fills it in too.
function setOwnMissionary(frm) {
	if (!frm.is_new() || frm.doc.missionary) return;
	frappe.db
		.get_value("Mit Directory Missionaries", { user: frappe.session.user }, "name")
		.then(({ message }) => message?.name && frm.set_value("missionary", message.name));
}
