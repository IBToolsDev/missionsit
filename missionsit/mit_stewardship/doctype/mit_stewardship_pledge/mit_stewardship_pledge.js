// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

{% include "missionsit/public/js/gift_form.js" %}

frappe.ui.form.on("Mit Stewardship Pledge", giftForm);

frappe.ui.form.on("Mit Stewardship Pledge", {
	refresh(frm) {
		frm.set_intro(frm.doc.__onload?.left_out, "orange");
	},
});
