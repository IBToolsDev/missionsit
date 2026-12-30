// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Giving Statement: a line at the top when the statement leaves out amounts in other currencies.

frappe.ui.form.on("Mit Stewardship Giving Statement", {
	refresh(frm) {
		frm.set_intro(frm.doc.__onload?.left_out, "orange");
	},
});
