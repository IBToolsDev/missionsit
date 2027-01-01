// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// The Needs Attention section of the Overview menu lists only what is waiting on the reader now, from
// missionsit.mit_overview.page.overview.overview.get_attention. Urgent rows and the reader's own tasks each
// get a link to their filtered list. Every other module with work waiting gets one link to its home, where
// the full Waiting on you list is, with the number of checks waiting there. A link leaves the menu once its
// work is done. The rows are read again when the reader moves to another page (at most every REFRESH_MS)
// and after any form is saved.

(() => {
	const SIDEBAR = "Overview";
	const SECTION = "Needs Attention";
	const METHOD = "missionsit.mit_overview.page.overview.overview.get_attention";
	const REFRESH_MS = 15000;
	const URGENT_ICON = "siren";
	const OWN_PAGE = "overview";
	let rows = null;
	let read_at = 0;
	let reading = null;
	let drawn = null;

	// An attention row's filters ({field: value} or {field: [operator, value]}) as a menu link's filters.
	// The list's filter bar knows a date range only as "Between"; spelled "between", the pair lands in a
	// single date box and is refused.
	const as_link_filters = (doctype, filters) =>
		Object.entries(filters || {}).map(([field, value]) => {
			if (!Array.isArray(value)) return [doctype, field, "=", value];
			const operator = value[0] === "between" ? "Between" : value[0];
			return [doctype, field, operator, value[1]];
		});

	const link = (fields) => ({
		type: "Link",
		child: 1,
		collapsible: 1,
		indent: 0,
		is_default_module: 0,
		keep_closed: 0,
		show_arrow: 0,
		...fields,
	});

	const badge = (count) => frappe.utils.escape_html(String(count));

	const row_link = (row) =>
		link({
			label: row.label,
			icon: row.icon,
			link_type: "DocType",
			link_to: row.doctype,
			filters: JSON.stringify(as_link_filters(row.doctype, row.filters)),
			suffix: badge(row.count),
		});

	function menu_items() {
		const waiting = (rows || []).filter((row) => row.count);
		if (!waiting.length) {
			return [
				link({
					label: __("Nothing waiting"),
					icon: "check-check",
					link_type: "Page",
					link_to: "overview",
				}),
			];
		}
		const alone = waiting.filter((row) => row.icon === URGENT_ICON || row.page === OWN_PAGE);
		const modules = new Map();
		for (const row of waiting) {
			if (alone.includes(row)) continue;
			const module = modules.get(row.page) || {
				label: row.module,
				page: row.page,
				icon: frappe.boot.module_sidebars[row.sidebar]?.header_icon || "circle-alert",
				checks: 0,
			};
			module.checks += 1;
			modules.set(row.page, module);
		}
		return [
			...alone.map(row_link),
			...[...modules.values()].map((module) =>
				link({
					label: module.label,
					icon: module.icon,
					link_type: "Page",
					link_to: module.page,
					suffix: badge(module.checks),
				}),
			),
		];
	}

	// Put the waiting rows under the section in the boot's copy of the menu, which the sidebar draws from.
	// False when the menu already shows them.
	function fill_section() {
		const sidebar = frappe.boot.module_sidebars && frappe.boot.module_sidebars[SIDEBAR];
		if (!sidebar || !rows) return false;
		const items = sidebar.items;
		const start = items.findIndex(
			(item) => item.type === "Section Break" && item.label === SECTION,
		);
		if (start < 0) return false;
		let end = start + 1;
		while (end < items.length && items[end].child && items[end].type !== "Section Break")
			end++;
		const fresh = menu_items();
		const key = JSON.stringify(fresh);
		if (key === drawn && end > start + 1) return false;
		drawn = key;
		items.splice(start + 1, end - start - 1, ...fresh);
		return true;
	}

	function redraw() {
		const sidebar = frappe.app && frappe.app.sidebar;
		if (!fill_section() || !sidebar || sidebar.current_module !== SIDEBAR) return;
		sidebar.load_sidebar_data();
		sidebar.make_sidebar();
	}

	function read() {
		if (reading) return reading;
		if (rows && Date.now() - read_at < REFRESH_MS) return Promise.resolve();
		reading = frappe
			.xcall(METHOD, {}, "GET")
			.then((found) => {
				rows = found || [];
				read_at = Date.now();
				redraw();
			})
			.catch((error) => console.warn("Needs Attention menu could not load", error))
			.finally(() => (reading = null));
		return reading;
	}

	function on_route() {
		const sidebar = frappe.app && frappe.app.sidebar;
		if (sidebar && sidebar.current_module === SIDEBAR) read();
	}

	$(document).on("sidebar_setup", () => setTimeout(on_route));
	$(document).on("save", () => {
		read_at = 0;
		on_route();
	});
	frappe.router.on("change", () => setTimeout(on_route));
})();
