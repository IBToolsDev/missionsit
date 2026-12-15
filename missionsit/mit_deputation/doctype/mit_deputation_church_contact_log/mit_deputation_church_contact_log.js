// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.ui.form.on("Mit Deputation Church Contact Log", {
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
});

// A new record is the signed-in missionary's own; the server fills it in too.
function setOwnMissionary(frm) {
	if (!frm.is_new() || frm.doc.missionary) return;
	frappe.db
		.get_value("Mit Directory Missionaries", { user: frappe.session.user }, "name")
		.then(({ message }) => message?.name && frm.set_value("missionary", message.name));
}
