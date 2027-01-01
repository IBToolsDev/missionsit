// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

import { onScopeDispose } from 'vue'
import { call, createResource } from 'frappe-ui'

const API = '/api/method/missionsit.api.web'

// Settings and the signed-in user, shared by every page.
export const site = createResource({ url: `${API}.get_site`, auto: true })

export function pageResource(method, params) {
  const resource = createResource({ url: `${API}.${method}`, params, auto: true })
  readOnPull(resource)
  return resource
}

// What the open page reads again when someone pulls it down on a phone (layouts/PullToRefresh.vue).
export const readers = new Set()

// When the read fails, the page keeps what it shows and the pull says so.
export function readOnPull(resource) {
  const read = () => resource.reload(undefined, { onError: () => resource.data && (resource.error = null) })
  readers.add(read)
  onScopeDispose(() => readers.delete(read))
}

// Church pins for the map: name and location only (see get_public_map_pins).
// Loaded on the pages that show the map, once, and kept.
export const directory = createResource({
  url: '/api/method/missionsit.mit_directory.api.get_public_map_pins',
})

export function loadDirectory() {
  if (!directory.data && !directory.loading) directory.fetch()
}

// The desk modules the signed-in member can open in the Member Portal. Loaded once, when first needed.
export const portalModules = createResource({ url: '/api/method/missionsit.api.portal.get_modules' })

export function loadPortalModules() {
  if (site.data?.user && !portalModules.data && !portalModules.loading) portalModules.fetch()
}

export async function signOut() {
  await call('logout')
  window.location.href = '/missions'
}
