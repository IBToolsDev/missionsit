// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Only the trip's own team can be chosen.

frappe.ui.form.on("Mit Trips Meeting", {
	setup(frm) {
		frm.set_query("participant", "attendance", () => ({ filters: { trip: frm.doc.trip } }));
	},
});
