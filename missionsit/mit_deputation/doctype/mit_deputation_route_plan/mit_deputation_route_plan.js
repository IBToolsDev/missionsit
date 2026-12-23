// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Route Plan: the stops drawn in order on a map, with the churches near the route that offer a
// place to stay (public/js/deputation_church_map.island.js, mountRoute). Create visits makes a
// planned Church Visit for each visit or meeting stop.

frappe.ui.form.on("Mit Deputation Route Plan", {
	setup(frm) {
		frm.set_query("church", "stops", () => ({
			query: "missionsit.mit_directory.doctype.mit_directory_church.mit_directory_church.search_churches",
		}));
	},
	onload: setOwnMissionary,
	refresh(frm) {
		drawRoute(frm);
		if (frm.is_new()) return;
		frm.add_custom_button(__("Create visits"), () => createVisits(frm));
		frm.add_custom_button(__("Church Map"), () => frappe.set_route("Form", "Mit Deputation Church Map"));
	},
	after_save: drawRoute,
});

// The reload after it would drop what is not saved, so that is saved first.
function createVisits(frm) {
	const go = () =>
		frappe
			.xcall(
				"missionsit.mit_deputation.doctype.mit_deputation_route_plan.mit_deputation_route_plan.create_visits",
				{ name: frm.doc.name },
			)
			.then((made) => {
				if (made) frappe.show_alert({ message: __("{0} visits created", [made]), indicator: "green" });
				frm.reload_doc();
			});
	if (frm.is_dirty()) frm.save().then(go);
	else go();
}

function drawRoute(frm) {
	const wrapper = frm.get_field("route_map").$wrapper;
	if (frm.is_new()) {
		wrapper.html(`<p class="text-muted">${__("Save the route to see it on the map.")}</p>`);
		return;
	}
	frm.route_map?.destroy?.();
	const target = $("<div></div>").appendTo(wrapper.empty())[0];
	import(`/assets/missionsit/js/deputation_church_map.island.js?v=${Date.now()}`)
		.then((mod) => {
			frm.route_map = mod.mountRoute(target, { name: frm.doc.name, height: "26rem" });
		})
		.catch((err) => {
			$(target).html(
				`<p class="text-muted">${frappe.utils.escape_html(__("The route map could not load: {0}", [err.message || err]))}</p>`,
			);
		});
}

// A new record is the signed-in missionary's own; the server fills it in too.
function setOwnMissionary(frm) {
	if (!frm.is_new() || frm.doc.missionary) return;
	frappe.db
		.get_value("Mit Directory Missionaries", { user: frappe.session.user }, "name")
		.then(({ message }) => message?.name && frm.set_value("missionary", message.name));
}
