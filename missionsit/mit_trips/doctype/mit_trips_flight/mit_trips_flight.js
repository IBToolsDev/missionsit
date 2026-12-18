// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Only the trip's own team can be chosen.

frappe.ui.form.on("Mit Trips Flight", {
	setup(frm) {
		frm.set_query("participant", "passengers", () => ({ filters: { trip: frm.doc.trip } }));
	},
});
