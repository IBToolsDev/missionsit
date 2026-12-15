// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).
//
// Letter editor loader. Included on every desk page (app_include_js). For each doctype that has the letter
// editor (frappe.boot.mit_letter_editor, from mit_correspondence_editor.extend_bootinfo) it mounts the editor
// island in place of the doctype's table of blocks. The island lives in letter_editor.island.js and is loaded
// only when such a form opens.

(() => {
	let registered = false;
	let island = null;

	const loadIsland = () =>
		(island ||= import(`/assets/missionsit/js/letter_editor.island.js?v=${Date.now()}`));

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
			frm.toggle_display(config.legacy_field, !hasBlocks);
		}
		try {
			const mod = await loadIsland();
			frm.__mit_letter_editor?.unmount();
			frm.__mit_letter_editor = mod.mount(host, { frm, config });
		} catch (err) {
			$(host).html(
				`<div class="text-muted small">${frappe.utils.escape_html(
					__("The letter editor could not load: {0}", [err.message || err]),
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
		});
	}

	register();
	$(document).on("app_ready", register);
})();
