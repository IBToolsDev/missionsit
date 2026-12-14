// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.ui.form.on("Mit Deputation Love Offering", {
	onload: setOwnMissionary,
	church_visit(frm) {
		if (!frm.doc.church_visit || frm.doc.church) return;
		frappe.db
			.get_value("Mit Deputation Church Visit", frm.doc.church_visit, "church")
			.then(({ message }) => message?.church && frm.set_value("church", message.church));
	},
});

// A new record is the signed-in missionary's own; the server fills it in too.
function setOwnMissionary(frm) {
	if (!frm.is_new() || frm.doc.missionary) return;
	frappe.db
		.get_value("Mit Directory Missionaries", { user: frappe.session.user }, "name")
		.then(({ message }) => message?.name && frm.set_value("missionary", message.name));
}
