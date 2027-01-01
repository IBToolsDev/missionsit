// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Church Map: the Church Directory on a map, for missionaries seeking support. The form only
// draws the map (public/js/deputation_church_map.island.js); its filters are never saved.
// Clicking a pin opens that church's profile.

frappe.ui.form.on("Mit Deputation Church Map", {
	refresh(frm) {
		frm.disable_save();
		frm.page.set_title(__("Church Map"));
		frm.page.clear_inner_toolbar();
		frm.add_custom_button(__("Church Directory"), () => frappe.set_route("List", "Mit Directory Church"));
		frm.add_custom_button(__("Book a visit"), () => frappe.new_doc("Mit Deputation Church Visit"));
		mountMap(frm);
	},
	view: reload,
	visits: reload,
	accommodation: reload,
	resources: reload,
});

function filtersOf(frm) {
	return {
		view: frm.doc.view || "All",
		visits: frm.doc.visits || "None",
		accommodation: frm.doc.accommodation || "None",
		resources: frm.doc.resources || "None",
	};
}

function reload(frm) {
	// Filters are the reader's own view, not a change to save.
	frm.doc.__unsaved = 0;
	frm.church_map?.reload(filtersOf(frm));
}

function mountMap(frm) {
	const wrapper = frm.get_field("map_html").$wrapper;
	if (frm.church_map && wrapper.find(".mit-dcm").length) {
		frm.church_map.reload(filtersOf(frm));
		return;
	}
	frm.church_map?.destroy();
	const target = $("<div></div>").appendTo(wrapper.empty())[0];
	import(`/assets/missionsit/js/deputation_church_map.island.js?v=${Date.now()}`)
		.then((mod) => {
			frm.church_map = mod.mount(target, {
				height: "calc(100vh - 300px)",
				filters: filtersOf(frm),
				onLoad(data) {
					// Filters only help those the map is for.
					["view", "visits", "accommodation", "resources"].forEach((f) => frm.toggle_display(f, data.access === "ok"));
				},
			});
		})
		.catch((err) => {
			$(target).html(
				`<div class="text-muted" style="padding: 48px 0; text-align: center">${frappe.utils.escape_html(
					__("The church map could not load: {0}", [err.message || err]),
				)}</div>`,
			);
		});
}
