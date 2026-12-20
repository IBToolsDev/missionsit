// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Groups a module's menu by how the reader uses each list: In Use, Rarely Used and Never Used, from
// missionsit.menu_groups.get_menu_groups. Links that open a page, such as Home, stay at the top. Inside
// each group the links keep the order the menu ships in, and Never Used starts closed. When the server
// says the reader has not used enough lists yet, the menu stays as it ships. The groups are read once a
// day, and again after the reader saves a record in a list that was not In Use.

(() => {
	const METHOD = "missionsit.menu_groups.get_menu_groups";
	const SIDEBARS = ["Missionary"];
	// Each group's key from the server, its heading, and whether it starts closed.
	const GROUPS = [
		["in_use", __("In Use"), 0],
		["rarely_used", __("Rarely Used"), 0],
		["never_used", __("Never Used"), 1],
	];
	const shipped = {};
	const found = {};
	const reading = {};

	const is_list = (item) => item.type === "Link" && item.link_type === "DocType";

	const heading = (label, keep_closed) => ({
		type: "Section Break",
		label,
		child: 0,
		collapsible: 1,
		hidden: 0,
		indent: 0,
		is_default_module: 0,
		keep_closed,
		show_arrow: 0,
	});

	// The menu's items for *groups*: the page links, then each group that has lists.
	function grouped_items(items, groups) {
		const result = items.filter((item) => !is_list(item) && item.type !== "Section Break");
		for (const [key, label, keep_closed] of GROUPS) {
			const names = groups[key] || [];
			const lists = items.filter((item) => is_list(item) && names.includes(item.link_to));
			if (!lists.length) continue;
			result.push(
				heading(label, keep_closed),
				...lists.map((item) => ({ ...item, child: 1 })),
			);
		}
		return result;
	}

	// Put the reader's groups into the boot's copy of the menu, which the sidebar draws from.
	function regroup(sidebar) {
		const entry = frappe.boot.module_sidebars && frappe.boot.module_sidebars[sidebar];
		if (!entry) return;
		shipped[sidebar] = shipped[sidebar] || entry.items.slice();
		const groups = found[sidebar] && found[sidebar].groups;
		entry.items = groups ? grouped_items(shipped[sidebar], groups) : shipped[sidebar].slice();
		const app_sidebar = frappe.app && frappe.app.sidebar;
		if (app_sidebar && app_sidebar.current_module === sidebar) {
			app_sidebar.load_sidebar_data();
			app_sidebar.make_sidebar();
		}
	}

	function read(sidebar, refresh = false) {
		if (reading[sidebar]) return;
		const today = frappe.datetime.get_today();
		if (!refresh && found[sidebar] && found[sidebar].read_on === today) return;
		reading[sidebar] = frappe
			.xcall(METHOD, { sidebar, refresh: refresh ? 1 : 0 }, "GET")
			.then((groups) => {
				const changed = JSON.stringify(groups) !== JSON.stringify(found[sidebar]?.groups);
				found[sidebar] = { groups, read_on: today };
				if (changed) regroup(sidebar);
			})
			.catch((error) => console.warn("Menu groups could not load", error))
			.finally(() => (reading[sidebar] = null));
	}

	function on_route() {
		const sidebar = frappe.app && frappe.app.sidebar && frappe.app.sidebar.current_module;
		if (SIDEBARS.includes(sidebar)) read(sidebar);
	}

	// A record saved in a list that was not In Use may move that list up.
	function on_save(event, doc) {
		for (const sidebar of SIDEBARS) {
			const groups = found[sidebar] && found[sidebar].groups;
			const lists = shipped[sidebar] || [];
			const in_menu = lists.some((item) => is_list(item) && item.link_to === doc?.doctype);
			if (in_menu && !(groups && groups.in_use.includes(doc.doctype))) read(sidebar, true);
		}
	}

	$(document).on("sidebar_setup", () => setTimeout(on_route));
	$(document).on("save", on_save);
	frappe.router.on("change", () => setTimeout(on_route));
})();
