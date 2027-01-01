// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Where a record, a list or a new form of a DocType opens: in the portal when the member has it there, and
// else in the desk, for an account with the desk.
import router from '@/router'
import { can, session } from '@/form/session'
import { listQuery, moduleOf, newRoute, recordPath } from '@/portal'
import { links } from '@/utils'

const here = () => router.currentRoute.value.params.module
const placeOf = (doctype) => moduleOf(doctype, here()) || (can('read', doctype) ? here() : null)

// The maps that are a page of their own on the desk, and part of a module's Home here.
const MAPS = { 'Mit Trips Map': '/portal/trips', 'Mit Deputation Church Map': '/portal/deputation' }

/** The address of a record here, or null when the member cannot open it in the portal. */
export function recordRoute(doctype, name) {
  const slug = name && placeOf(doctype)
  return slug ? recordPath(slug, doctype, name) : null
}

export const newFormRoute = (doctype, values) => newRoute(placeOf(doctype) || here(), doctype, values)

const openDesk = (url) => session.data?.has_desk && window.open(url, '_blank', 'noopener')

export function openRecord(doctype, name) {
  if (MAPS[doctype]) return router.push(MAPS[doctype])
  const route = recordRoute(doctype, name)
  return route ? router.push(route) : openDesk(links.deskForm(doctype, name))
}

export function openList(doctype, filters) {
  const slug = placeOf(doctype)
  return slug ? router.push({ path: `/portal/${slug}`, query: listQuery(doctype, filters) }) : openDesk(links.deskList(doctype, filters))
}

export const openNew = (doctype, values) => router.push(newFormRoute(doctype, values))

/** Open a link that a desk script wrote, such as /app/mit-trips/TRIP-1, in the portal. Returns whether it did. */
export function openDeskLink(href) {
  const [, slug, name] = href.match(/^\/(?:app|desk)\/([^/?#]+)(?:\/([^?#]+))?/) || []
  const doctype = slug && session.data?.can_read.find((d) => d.toLowerCase().replaceAll(' ', '-') === slug)
  if (!doctype) return false
  if (name) openRecord(doctype, decodeURIComponent(name))
  else openList(doctype)
  return true
}
