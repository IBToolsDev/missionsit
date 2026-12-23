// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Only what can still be had is offered: active listings, available goods and open events.

frappe.ui.form.on("Mit Marketplace Request", {
	setup(frm) {
		frm.set_query("listing", () => ({ filters: { status: "Active" } }));
		frm.set_query("good", () => ({ filters: { status: "Available" } }));
		frm.set_query("event", () => ({ filters: { status: "Open" } }));
	},

	refresh(frm) {
		const contact = frm.doc.__onload?.contact;
		if (contact) {
			frm.set_intro(
				__("The person who offered this has no account here. Call or write to them: {0}", [
					frappe.utils.escape_html(contact),
				]),
				"orange"
			);
		}
	},
});
