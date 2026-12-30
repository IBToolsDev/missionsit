// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

frappe.ui.form.on("Mit Stewardship Online Gift", {
	refresh(frm) {
		if (frm.doc.status !== "Needs Review" || !frm.perm[0]?.write) return;
		const settle = (method, question) =>
			frappe.confirm(question, async () => {
				await frm.call(method);
				frm.reload_doc();
			});
		frm.add_custom_button(__("Record What Was Charged"), () =>
			settle(
				"record_what_was_charged",
				__("Record the payment as a Donation and email the giver a receipt? Check it at the gateway first.")
			)
		).addClass("btn-primary");
		frm.add_custom_button(__("Close Without Recording"), () =>
			settle("close_review", __("Close this review? Refund the payment at the gateway first, if there is one."))
		);
	},
});
