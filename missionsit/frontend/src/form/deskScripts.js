// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Runs the desk's own form scripts (mit_*/doctype/*/*.js) in the portal, so that a form here fills in, filters
// and offers the same as there. They are written for the desk's `frappe` and `frm`; this file gives them the
// part of both that they use. A call that is missing here fails with its name in the console, and only the
// script that made it stops.
import { toast } from 'frappe-ui'
import { askFor, confirm, tell } from '@/form/dialogs'
import { wrap } from '@/form/dom'
import { openList, openNew, openRecord, recordRoute } from '@/form/places'
import { ask, plain, showError } from '@/form/request'
import { can, session } from '@/form/session'
import { __, lang } from '@/translation'
import { ago, day, links, money } from '@/utils'

// Everything but the scripts of lists, calendars, settings pages and the two maps, which have pages of their own.
const SCRIPTS = import.meta.glob([
  '../../../mit_*/doctype/*/*.js',
  '!../../../**/*_list.js',
  '!../../../**/*_calendar.js',
  '!../../../**/*_settings.js',
  '!../../../**/mit_trips_map.js',
  '!../../../**/mit_deputation_church_map.js',
])
// The desk loads these two on every page: the letter editor, and the warning about a private photo.
const ON_EVERY_FORM = () => Promise.all([import('../../../public/js/letter_editor.js'), import('../../../public/js/reader_photos.js')])

// What the scripts do when something happens: { [doctype]: { [event]: [function] } }.
const handlers = {}
// The form on screen.
let open = null

function listen(doctype, event, fn) {
  const events = typeof event === 'string' ? { [event]: fn } : event
  handlers[doctype] ||= {}
  for (const [name, handler] of Object.entries(events)) (handlers[doctype][name] ||= []).push(handler)
}

/** Run what the scripts do on *event* of *doctype*. An error in one is shown and stops only that one. */
async function trigger(frm, event, doctype = frm.doctype, name = frm.doc.name) {
  for (const handler of handlers[doctype]?.[event] || []) {
    try {
      await handler(frm, doctype, name)
    } catch (error) {
      console.error(error)
      showError(error)
    }
  }
}

let loaded = {}
/** Load the scripts of *doctype*, once. */
export function loadScripts(doctype) {
  provideDesk()
  loaded.everywhere ||= ON_EVERY_FORM().then(() => (window.missionsit.letter_desk = { setWide }))
  const file = doctype.toLowerCase().replaceAll(' ', '_')
  const path = Object.keys(SCRIPTS).find((key) => key.endsWith(`/${file}/${file}.js`))
  loaded[doctype] ||= path ? SCRIPTS[path]() : Promise.resolve()
  return Promise.all([loaded.everywhere, loaded[doctype]])
}

// Room to write a letter: hide the portal's menu beside it (style.css).
const setWide = (isWide) => document.body.classList.toggle('letter-wide', Boolean(isWide))

// --- frm ---------------------------------------------------------------------------------------------

/** The desk's `frm` for a form here. *page* does what touches the page: save, reload, show and scrollTo. */
export function makeFrm(model, payload, ui, page, appContext) {
  // The editor's preview asks for a letter that is not saved yet.
  if (model.isNew) model.doc.__islocal = 1
  const elements = {}
  const field = (fieldname) => {
    const df = model.byName[fieldname]
    if (!df) return undefined
    elements[fieldname] ||= document.createElement('div')
    return { df: { ...df, ...model.overrides[fieldname] }, $wrapper: wrap(elements[fieldname]), value: model.doc[fieldname] }
  }
  const frm = {
    // For the letter editor (form/letterEditor.js), which draws fields of the form itself.
    model,
    appContext,
    cleanups: [],
    doctype: model.doctype,
    docname: payload.name,
    doc: model.doc,
    meta: { fields: model.fields, title_field: payload.title_field, autoname: payload.autoname, istable: 0 },
    perm: [{ read: 1, write: payload.can.write ? 1 : 0, create: payload.can.create ? 1 : 0 }],
    tables: model.tables,
    titleOfUser: (id) => model.titles.User?.[id],
    setRow: (row, fieldname, value) => model.set(fieldname, value, row, row.parentfield),
    is_new: () => model.isNew,
    is_dirty: () => page.isDirty(),
    dirty: () => (ui.touched = true),
    save: () => page.save(),
    reload_doc: () => page.reload(),
    refresh: () => refresh(frm),
    refresh_field: () => {},
    refresh_fields: () => {},

    async set_value(fieldname, value) {
      const values = typeof fieldname === 'object' ? fieldname : { [fieldname]: value }
      for (const [name, given] of Object.entries(values)) await model.set(name, given)
    },
    set_query(fieldname, table, fn) {
      const query = fn || table
      model.queries[fn ? `${table}.${fieldname}` : fieldname] = (row) =>
        typeof query === 'function' ? query(model.doc, row?.doctype || frm.doctype, row?.name || model.doc.name) : query
    },
    add_child: (table, values) => model.addRow(table, values),
    clear_table: (table) => model.clearRows(table),
    trigger: (event, doctype, name) => trigger(frm, event, doctype, name),
    call(method, args) {
      const call = typeof method === 'object' ? method : { method, args }
      return xcall('run_doc_method', { dt: frm.doctype, dn: payload.name, method: call.method, args: call.args }).then((answer) =>
        answer?.docs ? answer : { message: answer },
      )
    },

    set_df_property: (fieldname, key, value) => model.setProp(fieldname, key, value),
    toggle_reqd: (fields, on) => [fields].flat().forEach((name) => model.setProp(name, 'reqd', on ? 1 : 0)),
    toggle_enable: (fields, on) => [fields].flat().forEach((name) => model.setProp(name, 'read_only', on ? 0 : 1)),
    toggle_display(fields, on) {
      for (const name of [fields].flat()) {
        model.setProp(name, 'hidden', on ? 0 : 1)
        // What a letter's form hides is set in the letter editor, so it can still be missing.
        if (model.letterField && !on) model.moved.add(name)
      }
    },
    get_field: field,
    fields_dict: new Proxy({}, { get: (_, name) => (typeof name === 'string' ? field(name) : undefined), has: (_, name) => name in model.byName }),
    scroll_to_field: (fieldname) => page.show(fieldname),

    add_custom_button(label, action, group) {
      const button = { label, group: group || null, isPrimary: false, run: () => page.press(action) }
      ui.buttons = [...ui.buttons.filter((other) => other.label !== label || other.group !== button.group), button]
      const handle = {
        addClass(names) {
          if (names?.includes('btn-primary')) {
            button.isPrimary = true
            ui.buttons = [...ui.buttons]
          }
          return handle
        },
        removeClass: () => handle,
        attr: () => handle,
      }
      return handle
    },
    clear_custom_buttons: () => (ui.buttons = []),
    remove_custom_button: (label) => (ui.buttons = ui.buttons.filter((button) => button.label !== label)),
    clearPage: () => Object.assign(ui, { buttons: [], notes: [], progress: [] }),
    page: { set_title: () => {}, clear_inner_toolbar: () => (ui.buttons = []) },
    set_intro(text, color = 'blue') {
      // Each refresh starts with none, so there is nothing to take away when a script has none.
      if (text) ui.notes = [...ui.notes, { text, color }]
    },
    dashboard: {
      set_headline: (html, color = 'blue') => (ui.notes = [...ui.notes.filter((note) => !note.isHeadline), { html, color, isHeadline: true }]),
      set_headline_alert: (html, color = 'blue') => frm.dashboard.set_headline(html, color),
      clear_headline: () => (ui.notes = ui.notes.filter((note) => !note.isHeadline)),
      add_progress: (title, percent, message) => (ui.progress = [...ui.progress.filter((bar) => bar.title !== title), { title, percent, message }]),
    },
  }
  model.onChange = (fieldname, row, table) =>
    row ? trigger(frm, fieldname, model.byName[table].options, row.name) : trigger(frm, fieldname)
  model.onRows = (what, table, row) => trigger(frm, `${table}_${what}`, model.byName[table].options, row.name)
  return frm
}

/** Show *frm* to the scripts: the first time with its setup and onload, and then, each time, with refresh. */
export async function start(frm) {
  open = frm
  await trigger(frm, 'setup')
  await trigger(frm, 'onload')
  await refresh(frm)
}

export async function refresh(frm) {
  frm.clearPage()
  await trigger(frm, 'refresh')
}

export const runEvent = trigger
/** Put away *frm*: its page closes, or shows the record anew. */
export function leave(frm) {
  frm.__mit_letter_editor?.unmount()
  for (const clean of frm.cleanups.splice(0)) clean()
  setWide(false)
  if (open === frm) open = null
}

// --- frappe ------------------------------------------------------------------------------------------

const two = (n) => String(n).padStart(2, '0')
const isoDay = (date) => `${date.getFullYear()}-${two(date.getMonth() + 1)}-${two(date.getDate())}`
const toDate = (value) => {
  if (value instanceof Date) return value
  const [year, month, date, hours = 0, minutes = 0, seconds = 0] = String(value).split(/[-T: .]/).map(Number)
  return new Date(year, month - 1, date, hours, minutes, seconds)
}
const shifted = (value, days, months = 0) => {
  const date = toDate(value)
  const wanted = date.getDate()
  if (months) {
    date.setDate(1)
    date.setMonth(date.getMonth() + months)
    date.setDate(Math.min(wanted, new Date(date.getFullYear(), date.getMonth() + 1, 0).getDate()))
  }
  date.setDate(date.getDate() + days)
  return isoDay(date)
}
const datetime = {
  get_today: () => isoDay(new Date()),
  nowdate: () => isoDay(new Date()),
  now_date: () => isoDay(new Date()),
  now_datetime() {
    const now = new Date()
    return `${isoDay(now)} ${two(now.getHours())}:${two(now.getMinutes())}:${two(now.getSeconds())}`
  },
  add_days: (value, days) => shifted(value, days),
  add_months: (value, months) => shifted(value, 0, months),
  get_day_diff: (to, from) => Math.round((toDate(String(to).slice(0, 10)) - toDate(String(from).slice(0, 10))) / 86400000),
  str_to_obj: toDate,
  str_to_user: (value) => day(value),
  prettyDate: (value) => ago(value),
}

const ROUTES = {
  Form: (doctype, name) => openRecord(doctype, name || doctype),
  List: (doctype, filters) => openList(doctype, typeof filters === 'object' ? filters : undefined),
}

function escapeHtml(value) {
  const box = document.createElement('span')
  box.textContent = value ?? ''
  return box.innerHTML.replaceAll('"', '&quot;').replaceAll("'", '&#39;')
}

function debounce(fn, wait) {
  let timer
  return (...args) => {
    clearTimeout(timer)
    timer = setTimeout(() => fn(...args), wait)
  }
}

async function copyText(text) {
  try {
    await navigator.clipboard.writeText(text)
    toast.success(__('Copied'))
  } catch {
    // A browser keeps pages off the clipboard on a site without https.
    window.prompt(__('Copy'), text)
  }
}

// An answer with jQuery's always(), for a script that waits for one.
function settled(promise) {
  promise.always = (fn) => settled(promise.then(fn, fn))
  const then = promise.then.bind(promise)
  promise.then = (...fns) => settled(then(...fns))
  return promise
}

// An error is shown here, as the desk shows it, and also stops the script that asked.
async function xcall(method, args, type = 'POST') {
  try {
    return await ask(method, args, type)
  } catch (error) {
    showError(error)
    throw error
  }
}

const rowOf = (doctype, name) => {
  if (!open) return undefined
  if (doctype === open.doctype) return open.doc
  for (const df of open.meta.fields) {
    if (df.fieldtype !== 'Table' || df.options !== doctype) continue
    const row = (open.doc[df.fieldname] || []).find((other) => other.name === name)
    if (row) return Object.assign(row, { parentfield: df.fieldname })
  }
  return undefined
}

class Dialog {
  constructor({ title, fields, primary_action_label: label, primary_action: action, secondary_action_label: other, secondary_action: onOther }) {
    const asked = askFor({ fields, title, label, other, onOther, closeFirst: false, onSubmit: (values) => open && action?.(values) })
    const elements = Object.fromEntries(asked.model.fields.map((df) => [df.fieldname, document.createElement('div')]))
    asked.model.elementOf = (name) => elements[name]
    this.fields_dict = Object.fromEntries(asked.model.fields.map((df) => [df.fieldname, { df, $wrapper: wrap(elements[df.fieldname]) }]))
    Object.assign(this, { asked, get_value: (name) => asked.model.doc[name], set_value: (name, value) => asked.model.set(name, value) })
  }
  show() {
    this.dialog = this.asked.open()
  }
  hide() {
    this.dialog?.close()
  }
}

function provideDesk() {
  if (window.frappe?.isPortal) return
  const { user, full_name: fullName, roles, currency, boot } = session.data
  window.__ = __
  window.$ ||= wrap
  window.format_currency = (value, code) => money(value, code || currency)
  window.locals = new Proxy({}, { get: (_, doctype) => new Proxy({}, { get: (_row, name) => rowOf(doctype, name) }) })
  window.frappe = {
    isPortal: true,
    // The server adds mit_letter_editor and mit_reader_photos, as it does for the desk.
    boot: { lang, sysdefaults: { currency }, ...boot },
    session: { user, user_fullname: fullName },
    user_roles: roles,
    user: { name: user, full_name: (id) => (id === user ? fullName : open?.titleOfUser?.(id)) || id, has_role: (role) => [role].flat().some((r) => roles.includes(r)) },
    route_options: null,
    provide: (path) => path.split('.').reduce((at, key) => (at[key] ||= {}), window),
    ui: { form: { on: listen }, Dialog },
    xcall,
    call: ({ method, args, type }) => settled(xcall(method, args, type).then((message) => ({ message }))),
    // The letter editor is the one bundle that a form asks for.
    require: async () => (await import('@/form/letterEditor')).loadLetterEditor(),
    dom: { freeze: (message) => toast.info(message), unfreeze: () => {} },
    db: {
      get_value: (doctype, filters, fieldname) =>
        ask('frappe.client.get_value', { doctype, filters, fieldname }).then((message) => ({ message }), () => ({ message: null })),
    },
    model: {
      can_create: (doctype) => can('create', doctype),
      can_read: (doctype) => can('read', doctype),
      async set_value(doctype, name, fieldname, value) {
        const row = rowOf(doctype, name)
        const values = typeof fieldname === 'object' ? fieldname : { [fieldname]: value }
        for (const [key, given] of Object.entries(values)) {
          if (row && row !== open.doc) await open.setRow(row, key, given)
          else await open?.set_value(key, given)
        }
      },
    },
    get_meta: (doctype) => ({ name: doctype, fields: open?.tables?.[doctype]?.fields || (doctype === open?.doctype ? open.meta.fields : []) }),
    new_doc: (doctype, values) => openNew(doctype, values),
    set_route(...parts) {
      const [kind, ...rest] = parts.flat()
      const options = window.frappe.route_options
      window.frappe.route_options = null
      if (kind === 'List' && options && !rest[1]) rest[1] = options
      return ROUTES[kind]?.(...rest)
    },
    confirm: (message, yes, no) => confirm(plain(message)).then((answer) => (answer ? yes?.() : no?.())).catch(showError),
    prompt: (fields, callback, title, label) => askFor({ fields, title, label, onSubmit: callback }).open(),
    msgprint: (message, title) => tell(plain(message?.message ?? message), message?.title ?? title),
    throw(message) {
      throw new Error(plain(message))
    },
    show_alert(alert, seconds) {
      const { message, indicator } = typeof alert === 'object' ? alert : { message: alert }
      const show = { red: toast.error, orange: toast.warning, yellow: toast.warning, green: toast.success }[indicator] || toast.info
      show(plain(message), seconds ? { duration: seconds * 1000 } : undefined)
    },
    datetime,
    scrub: (text) => String(text).replaceAll(/[ -]/g, '_').toLowerCase(),
    utils: {
      debounce,
      is_xs: () => window.innerWidth < 768,
      is_sm: () => window.innerWidth >= 768 && window.innerWidth < 1024,
      copy_to_clipboard: copyText,
      escape_html: escapeHtml,
      get_form_link: (doctype, name) => (recordRoute(doctype, name) ? `/missions${recordRoute(doctype, name)}` : links.deskForm(doctype, name)),
    },
  }
}
