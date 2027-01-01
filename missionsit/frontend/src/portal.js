// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Where things are in the Member Portal: which module lists a DocType, and a list's address.
import { portalModules } from '@/data'

export const OVERVIEW = 'overview'

/** The member's module with this slug. */
export const findModule = (slug) => (portalModules.data || []).find((m) => m.slug === slug)

/** The slug of the module that lists *doctype*: *current* when it does, then the DocType's own, and the
 * Overview, which repeats lists of other modules, last. */
export function moduleOf(doctype, current) {
  const has = (m) => m?.doctypes.some((d) => d.doctype === doctype)
  const inOrder = [findModule(current), ...(portalModules.data || [])].filter((m) => m && m.slug !== OVERVIEW)
  return (inOrder.find(has) || [findModule(OVERVIEW)].find(has))?.slug
}

// A longer filter, such as one that names every record to open, is kept in the browser instead of the address.
const LONGEST = 1500
const KEPT = 'kept'
const keyOf = (doctype) => `portal-filters:${doctype}`

/** The address query of the list of *doctype* with *filters*, as the Homes write them. */
export function listQuery(doctype, filters) {
  const query = { type: doctype }
  if (!filters || !Object.keys(filters).length) return query
  const text = JSON.stringify(filters)
  if (text.length > LONGEST) sessionStorage.setItem(keyOf(doctype), text)
  return { ...query, filters: text.length > LONGEST ? KEPT : text }
}

/** The filters in a list's address, as text for get_records. */
export function queryFilters(query) {
  if (query.filters !== KEPT) return query.filters || undefined
  return sessionStorage.getItem(keyOf(query.type)) || undefined
}

/** The address of a record under the module *slug*. */
export const recordPath = (slug, doctype, name) => `/portal/${slug}/${encodeURIComponent(doctype)}/${encodeURIComponent(name)}`

/** The address of a new record's form, starting with *values*. */
export function newRoute(slug, doctype, values) {
  const given = Object.entries(values || {}).filter(([, value]) => value !== null && value !== undefined && value !== '' && typeof value !== 'object')
  return {
    path: `/portal/${slug}/${encodeURIComponent(doctype)}/new`,
    query: given.length ? { values: JSON.stringify(Object.fromEntries(given)) } : {},
  }
}
