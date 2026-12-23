// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Missionary: a missionary without directory access still finds their own sending church.

frappe.ui.form.on("Mit Directory Missionaries", {
	setup(frm) {
		frm.set_query("sending_church", () => ({
			query: "missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church.search_churches",
		}));
	},
});
