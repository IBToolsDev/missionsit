// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Opens the desk's letter editor (public/js/letter_editor.bundle.js) in the portal's forms. letter_editor.js
// puts it in place of a letter's table of blocks, as on the desk; this file gives it the desk's controls and
// libraries that it asks for. It loads only with a letter.
import { h, render } from 'vue'
import Sortable from 'sortablejs'
import FormField from '@/components/form/FormField.vue'
import { showError } from '@/form/request'
import { makeTextEditor } from '@/form/textEditor'
import { upload } from '@/form/upload'
import { __, lang } from '@/translation'

/** A control of the desk: formatted text, or a field of the form. */
function makeControl({ parent, df, frm }) {
  if (df.fieldtype === 'Text Editor' && !frm) {
    const editor = makeTextEditor(parent, { readOnly: Boolean(df.read_only), label: __('Text') })
    return { quill: editor.quill, set_value: editor.set, get_value: editor.get }
  }
  // A field that the editor takes over from the form is hidden there, and shown and required here.
  const { model } = frm
  model.moved.add(df.fieldname)
  const shown = { ...model, stateOf: (field, row, table) => ({ ...model.stateOf(field, row, table), hidden: false }) }
  const node = h(FormField, { model: shown, df: model.byName[df.fieldname] })
  node.appContext = frm.appContext
  render(node, parent)
  frm.cleanups.push(() => render(null, parent))
  return { set_value() {}, get_value: () => model.doc[df.fieldname] }
}

/** The desk's upload dialog, as the browser's own choice of a file. */
class FileUploader {
  constructor({ doctype, docname, restrictions, make_attachments_public: isPublic, upload_notes: note, on_success: done }) {
    const input = Object.assign(document.createElement('input'), { type: 'file', accept: restrictions?.allowed_file_types?.join(',') || '' })
    input.onchange = async () => {
      if (!input.files[0]) return
      try {
        done(await upload(input.files[0], { doctype, name: docname, isPublic: Boolean(isPublic) }))
      } catch (error) {
        showError(error)
      }
    }
    if (note) window.frappe.confirm(note, () => input.click())
    else input.click()
  }
}

// The editor writes dates with moment; it uses one format.
const moment = (value) => ({
  format: () => new Date(`${String(value).slice(0, 10)}T00:00:00`).toLocaleDateString(lang, { day: 'numeric', month: 'long', year: 'numeric' }),
})

// Its menu opens with Bootstrap on the desk.
function openMenus(event) {
  const button = event.target.closest?.('.mle [data-toggle="dropdown"]')
  for (const menu of document.querySelectorAll('.mle .dropdown-menu.show')) {
    if (menu.previousElementSibling === button) continue
    menu.classList.remove('show')
    menu.previousElementSibling?.setAttribute('aria-expanded', 'false')
  }
  if (!button) return
  const isOpen = button.nextElementSibling.classList.toggle('show')
  button.setAttribute('aria-expanded', String(isOpen))
}

let ready = null
export function loadLetterEditor() {
  ready ||= (async () => {
    window.Sortable = Sortable
    window.moment ||= moment
    window.cint ||= (value) => parseInt(value, 10) || 0
    window.frappe.ui.form.make_control = makeControl
    window.frappe.ui.FileUploader = FileUploader
    document.addEventListener('click', openMenus)
    await import('../../../public/js/letter_editor.bundle.js')
  })()
  return ready
}
