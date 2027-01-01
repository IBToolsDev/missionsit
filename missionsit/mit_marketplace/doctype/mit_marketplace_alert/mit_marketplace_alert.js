// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// See matching listings opens the Active listings of the alert's type and place.

frappe.ui.form.on("Mit Marketplace Alert", {
	refresh(frm) {
		if (frm.is_new()) return;
		frm.add_custom_button(__("See matching listings"), () => {
			const filters = { status: "Active" };
			for (const field of ["listing_type", "country", "state_province", "city"]) {
				if (frm.doc[field]) filters[field] = frm.doc[field];
			}
			frappe.set_route("List", "Mit Marketplace Listing", filters);
		});
	},
});
