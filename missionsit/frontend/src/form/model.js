// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// The data of a form: its values, and the rules that the DocType gives its fields. A field or a row is shown,
// required or read-only here when it is on the desk. Dialogs use it too, with fields of their own.
import { reactive } from 'vue'
import { ask } from '@/form/request'

const LAYOUT = ['Tab Break', 'Section Break', 'Column Break']
const VALUELESS = [...LAYOUT, 'HTML', 'Button', 'Heading', 'Fold', 'Image']
export const TABLES = ['Table', 'Table MultiSelect']

export const hasValue = (value) => (Array.isArray(value) ? value.length > 0 : value !== null && value !== undefined && value !== '')
export const isLink = (df) => df.fieldtype === 'Link' || df.fieldtype === 'Dynamic Link'

const compiled = new Map()
/** The value of a DocType's `eval:` expression. */
function run(expression, doc, parent) {
  if (!compiled.has(expression)) {
    compiled.set(expression, new Function('doc', 'parent', 'frappe', `return (${expression.slice(5).trim().replace(/;+$/, '')})`))
  }
  return compiled.get(expression)(doc, parent, window.frappe)
}

/** Whether *expression*, a field's name or `eval:` and code, holds for *doc*; *otherwise* when it cannot tell. */
export function holds(expression, doc, parent, otherwise = true) {
  if (!expression) return otherwise
  try {
    const value = expression.startsWith('eval:') ? run(expression, doc, parent) : doc[expression]
    return Array.isArray(value) ? value.length > 0 : Boolean(value)
  } catch {
    return otherwise
  }
}

/** *fields* as tabs of sections of columns. Fields above the first Tab Break have a tab of their own. */
export function layoutOf(fields) {
  const tabs = []
  let tab, section
  const openTab = (df) => tabs.push((tab = { key: df?.fieldname || '__first', df, label: df?.label || '', sections: [] }))
  const openSection = (df) => {
    if (!tab) openTab()
    tab.sections.push((section = { key: df?.fieldname || `${tab.key}-first`, df, columns: [[]] }))
  }
  for (const df of fields) {
    if (df.fieldtype === 'Tab Break') {
      openTab(df)
      section = null
    } else if (df.fieldtype === 'Section Break') openSection(df)
    else {
      if (!section) openSection()
      if (df.fieldtype === 'Column Break') section.columns.push([])
      else section.columns.at(-1).push(df)
    }
  }
  return tabs
}

let made = 0
const pathOf = (fieldname, table) => (table ? `${table}.${fieldname}` : fieldname)
const text = (value) => (hasValue(value) ? String(value) : '')

/** The model of one form. *onChange* is told of each changed field, and *onRows* of each row added or removed. */
export function createModel({ doctype, fields, tables = {}, doc = {}, titles = {}, canWrite = true, isNew = true, letterField = null }) {
  const values = fields.filter((df) => !VALUELESS.includes(df.fieldtype))
  const byName = Object.fromEntries(fields.map((df) => [df.fieldname, df]))
  doc.name ||= 'new'
  for (const df of values) doc[df.fieldname] ??= TABLES.includes(df.fieldtype) ? [] : null

  const model = {
    doctype, fields, tables, canWrite, isNew, letterField, byName,
    doc: reactive(doc),
    titles: reactive(titles),
    // By the path of a field (errorPath): what is wrong with it.
    errors: reactive({}),
    // What a desk script set on a field: { [path]: { read_only: 1 } }.
    overrides: reactive({}),
    queries: {},
    // The fields that the letter editor shows in place of the form.
    moved: new Set(),
    onChange: null,
    onRows: null,
  }

  const fieldsOf = (table) => (table ? tables[byName[table].options].fields : fields)
  model.fieldsOf = fieldsOf
  model.prop = (df, key, table) => model.overrides[pathOf(df.fieldname, table)]?.[key] ?? df[key]
  model.setProp = (fieldname, key, value, table) => {
    const path = pathOf(fieldname, table)
    model.overrides[path] = { ...model.overrides[path], [key]: value }
  }

  // --- Rules ---

  model.stateOf = (df, row, table) => {
    const own = row || model.doc
    const parent = row ? model.doc : undefined
    const readOnly = Boolean(
      !canWrite ||
        model.prop(df, 'read_only', table) ||
        (df.read_only_depends_on && holds(df.read_only_depends_on, own, parent, false)) ||
        (df.set_only_once && !isNew && !row && hasValue(original[df.fieldname])),
    )
    let hidden = Boolean(model.prop(df, 'hidden', table)) || !holds(df.depends_on, own, parent)
    // As on the desk, what cannot be filled in and is empty is not worth a line.
    if (readOnly && !VALUELESS.includes(df.fieldtype)) {
      const value = own[df.fieldname]
      if (!hasValue(value) || (!canWrite && ['Check', 'Rating'].includes(df.fieldtype) && !Number(value))) hidden = true
    }
    const reqd = !readOnly && Boolean(model.prop(df, 'reqd', table) || (df.mandatory_depends_on && holds(df.mandatory_depends_on, own, parent, false)))
    return { hidden, readOnly, reqd }
  }
  model.isSectionOpen = (section, row, table) =>
    (!section.df || holds(section.df.depends_on, row || model.doc, model.doc)) && !(section.df && model.prop(section.df, 'hidden', table)) &&
    section.columns.some((column) => column.some((df) => !model.stateOf(df, row, table).hidden))
  model.isTabOpen = (tab) => holds(tab.df?.depends_on, model.doc) && !tab.df?.hidden && tab.sections.some((section) => model.isSectionOpen(section))

  model.errorPath = (fieldname, row, table) => (row ? `${table}:${row.name}:${fieldname}` : fieldname)

  /** Mark what is required and missing, and return it: [{ df, row, table }]. */
  model.findMissing = () => {
    for (const key of Object.keys(model.errors)) delete model.errors[key]
    const missing = []
    const look = (list, row, table) => {
      for (const df of list) {
        if (VALUELESS.includes(df.fieldtype)) continue
        const { hidden, reqd } = model.stateOf(df, row, table)
        const value = (row || model.doc)[df.fieldname]
        if ((!hidden || (!row && model.moved.has(df.fieldname))) && reqd && !hasValue(typeof value === 'string' ? value.trim() : value)) {
          missing.push({ df, row, table })
          model.errors[model.errorPath(df.fieldname, row, table)] = true
        }
        if (!row && !hidden && TABLES.includes(df.fieldtype)) for (const child of value || []) look(fieldsOf(df.fieldname), child, df.fieldname)
      }
    }
    look(fields)
    return missing
  }

  // --- Names of linked records ---

  model.titleOf = (linked, name) => model.titles[linked]?.[name] || name
  model.learnTitle = (linked, name, title) => {
    if (linked && name && title && title !== name) model.titles[linked] = { ...model.titles[linked], [name]: title }
  }
  model.linkedTo = (df, row) => (df.fieldtype === 'Dynamic Link' ? (row || model.doc)[df.options] : df.options)
  /** What limits the records a link offers: what a desk script set, or else the DocType's own filters. */
  model.linkQuery = (df, row, table) => {
    const query = model.queries[pathOf(df.fieldname, table)]
    if (query) return query(row) || {}
    if (!df.link_filters) return {}
    const filters = JSON.parse(df.link_filters).map((filter) =>
      filter.map((part) => (typeof part === 'string' && part.startsWith('eval:') ? run(part, row || model.doc, model.doc) : part)),
    )
    return { filters }
  }

  // --- Changes ---

  /** Set a field, fill in what comes from the record it links to, and tell the desk's scripts. */
  model.set = async (fieldname, value, row, table) => {
    const own = row || model.doc
    const df = fieldsOf(table).find((field) => field.fieldname === fieldname)
    if (!df) {
      own[fieldname] = value
      return
    }
    if (df.fieldtype === 'Table') {
      model.clearRows(fieldname)
      for (const given of value || []) model.addRow(fieldname, given, true)
      return
    }
    if (text(own[fieldname]) === text(value)) return
    own[fieldname] = value === undefined ? null : value
    delete model.errors[model.errorPath(fieldname, row, table)]
    if (isLink(df)) await fillFrom(df, row, table)
    await model.onChange?.(fieldname, row, table)
  }

  async function fillFrom(df, row, table) {
    const own = row || model.doc
    const name = own[df.fieldname]
    const linked = model.linkedTo(df, row)
    const filled = fieldsOf(table).filter((field) => field.fetch_from?.startsWith(`${df.fieldname}.`) && !(field.fetch_if_empty && hasValue(own[field.fieldname])))
    if (!name) {
      for (const field of filled) await model.set(field.fieldname, null, row, table)
      return
    }
    if (!model.titles[linked]?.[name]) {
      ask('frappe.desk.search.get_link_title', { doctype: linked, docname: name }).then((title) => model.learnTitle(linked, name, title), () => {})
    }
    if (!filled.length) return
    // The server fills these in on save as well, so a record that the member may not read is no error here.
    const found = await ask('frappe.client.validate_link_and_fetch', {
      doctype: linked,
      docname: name,
      fields_to_fetch: filled.map((field) => field.fetch_from.split('.')[1]),
    }).catch(() => null)
    if (!found?.name || own[df.fieldname] !== name) return
    for (const field of filled) await model.set(field.fieldname, found[field.fetch_from.split('.')[1]] ?? null, row, table)
  }
  model.fillFromLinks = () => Promise.all(values.filter((df) => isLink(df) && model.doc[df.fieldname]).map((df) => fillFrom(df)))

  // --- Rows ---

  const number = (rows) => rows.forEach((row, index) => (row.idx = index + 1))
  const rowsOf = (table) => (model.doc[table] ||= [])
  model.addRow = (table, given = {}, quiet = false) => {
    const child = tables[byName[table].options]
    const rows = rowsOf(table)
    rows.push({ ...child.blank, ...given, doctype: byName[table].options, name: `new-${++made}`, __islocal: 1 })
    number(rows)
    delete model.errors[table]
    const row = rows.at(-1)
    if (!quiet) model.onRows?.('add', table, row)
    return row
  }
  model.removeRow = (table, row) => {
    const rows = rowsOf(table)
    rows.splice(rows.findIndex((other) => other.name === row.name), 1)
    number(rows)
    model.onRows?.('remove', table, row)
  }
  model.moveRow = (table, row, by) => {
    const rows = rowsOf(table)
    const at = rows.findIndex((other) => other.name === row.name)
    if (!rows[at + by]) return
    rows.splice(at + by, 0, rows.splice(at, 1)[0])
    number(rows)
  }
  model.clearRows = (table) => rowsOf(table).splice(0)

  // --- What to save ---

  const rowValues = (table, rows) =>
    (rows || []).map((row) => ({
      name: row.name,
      ...Object.fromEntries(fieldsOf(table).filter((df) => !VALUELESS.includes(df.fieldtype)).map((df) => [df.fieldname, row[df.fieldname] ?? null])),
    }))
  const valueOf = (df) => (TABLES.includes(df.fieldtype) ? rowValues(df.fieldname, model.doc[df.fieldname]) : (model.doc[df.fieldname] ?? null))
  const original = Object.fromEntries(values.map((df) => [df.fieldname, JSON.parse(JSON.stringify(valueOf(df)))]))
  const isSame = (df, value) => {
    const before = original[df.fieldname]
    if (TABLES.includes(df.fieldtype)) return JSON.stringify(value) === JSON.stringify(before)
    return df.fieldtype === 'Check' ? Number(value || 0) === Number(before || 0) : text(value) === text(before)
  }
  const pick = (keep) => Object.fromEntries(values.map((df) => [df, valueOf(df)]).filter(([df, value]) => keep(df, value)).map(([df, value]) => [df.fieldname, value]))

  /** The fields that differ from the saved record, or from how a new one started. */
  model.changes = () => pick((df, value) => !isSame(df, value))
  /** What a save sends: the changes, or everything that a new record has. */
  model.toSave = () => (isNew ? pick((df, value) => df.fieldtype === 'Check' || hasValue(value) || hasValue(original[df.fieldname])) : model.changes())
  return model
}
