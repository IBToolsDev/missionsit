// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).
//
// Letter editor loader. Included on every desk page (app_include_js), and kept small. For each doctype that
// has the letter editor (frappe.boot.mit_letter_editor, from missionsit.mit_configs.editor.api.extend_bootinfo) it
// mounts the editor in place of the doctype's table of blocks. The editor itself is letter_editor.bundle.js,
// built by `bench build` and loaded only when such a form opens.

(() => {
	let registered = false;
	let editor = null;

	const loadEditor = () =>
		(editor ||= frappe.require("letter_editor.bundle.js").then(() => {
			// frappe.require resolves even when the file fails to load.
			if (!window.missionsit?.letter_editor) {
				editor = null;
				throw new Error(__("Run bench build for missionsit."));
			}
			return window.missionsit.letter_editor;
		}));

	async function mount(frm, config) {
		const field = frm.fields_dict[config.blocks_field];
		if (!field) return;
		field.$wrapper.addClass("mit-letter-editor-field");
		let host = field.$wrapper.children(".mit-letter-editor-host")[0];
		if (!host) {
			host = document.createElement("div");
			host.className = "mit-letter-editor-host";
			field.$wrapper.append(host);
		}
		const hasBlocks = (frm.doc[config.blocks_field] || []).length > 0;
		if (config.legacy_field && frm.fields_dict[config.legacy_field]) {
			frm.toggle_display(config.legacy_field, !hasBlocks && !!frm.doc[config.legacy_field]);
		}
		try {
			const mod = await loadEditor();
			frm.__mit_letter_editor?.unmount();
			frm.__mit_letter_editor = mod.mount(host, { frm, config });
		} catch (err) {
			$(host).html(
				`<div class="text-muted small">${frappe.utils.escape_html(
					__("The editor could not load: {0}", [err.message || err]),
				)}</div>`,
			);
		}
	}

	function register() {
		const registry = frappe.boot && frappe.boot.mit_letter_editor;
		if (registered || !registry) return;
		registered = true;
		Object.entries(registry).forEach(([doctype, config]) => {
			frappe.ui.form.on(doctype, {
				refresh(frm) {
					mount(frm, config);
				},
				before_save(frm) {
					frm.__mit_letter_editor?.flush();
				},
			});
			// The editor draws these on the page, so redraw when they change on the form.
			const touch = (frm) => frm.__mit_letter_editor?.touch();
			["missionary", config.title_field, config.cover_field, config.date_field, config.issue_field,
				config.page_field, config.sides_field]
				.filter(Boolean)
				.forEach((fieldname) => frappe.ui.form.on(doctype, fieldname, touch));
		});
	}

	// Room to write: hide Desk's two sidebars and use the full width, on the letter's page only. The app
	// sidebar is folded for this page and the full width is set on the body without saving it, so the
	// viewer's own Desk settings are untouched and come back on any other page.
	function setWide(wide, frm) {
		frm?.sidebar?.sidebar?.parent().toggle(!wide);
		const sidebar = frappe.app?.sidebar;
		const body = $(document.body);
		if (wide) {
			sidebar?.fold_for_page?.();
			body.addClass("full-width mit-letter-wide");
		} else {
			sidebar?.unfold_after_leaving_page?.();
			if (body.hasClass("mit-letter-wide")) {
				body.removeClass("mit-letter-wide full-width");
				frappe.ui.toolbar?.set_fullwidth_if_enabled?.();
			}
		}
		body.trigger("toggleFullWidth");
	}
	frappe.provide("missionsit");
	missionsit.letter_desk = { setWide };

	function unfoldElsewhere() {
		const route = frappe.get_route();
		const registry = frappe.boot?.mit_letter_editor || {};
		if (route[0] === "Form" && registry[route[1]]) return;
		setWide(false);
	}

	let watching = false;
	function watchRoutes() {
		if (watching || !frappe.router?.on) return;
		watching = true;
		frappe.router.on("change", unfoldElsewhere);
	}

	register();
	watchRoutes();
	$(document).on("app_ready", () => {
		register();
		watchRoutes();
	});
})();
