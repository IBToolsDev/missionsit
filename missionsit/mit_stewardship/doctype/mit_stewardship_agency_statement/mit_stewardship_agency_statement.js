// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Agency Statement: a line at the top when the recorded gifts leave out amounts in other currencies.

frappe.ui.form.on("Mit Stewardship Agency Statement", {
	refresh(frm) {
		frm.set_intro(frm.doc.__onload?.left_out, "orange");
	},
});
