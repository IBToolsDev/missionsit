// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Missionary: a missionary without directory access still finds their own sending church, and their own name
// is on the next new record.

frappe.ui.form.on("Mit Directory Missionaries", {
	setup(frm) {
		frm.set_query("sending_church", () => ({
			query: "missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church.search_churches",
		}));
	},
	after_save(frm) {
		// The server keeps this default (own_names.py); this page read it before the record was there.
		const isAdmin = frappe.user.has_role(["System Manager", "Organization Admin"]);
		if (frm.doc.user === frappe.session.user && !isAdmin) {
			frappe.defaults.set_user_default_local("missionary", frm.doc.name);
		}
	},
});
