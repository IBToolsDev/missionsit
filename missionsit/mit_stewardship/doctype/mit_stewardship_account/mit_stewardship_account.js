// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Account: a line at the top when the balance leaves out amounts in other currencies.

frappe.ui.form.on("Mit Stewardship Account", {
	refresh(frm) {
		frm.set_intro(frm.doc.__onload?.left_out, "orange");
	},
});
