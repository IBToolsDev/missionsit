// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

import { computed, onScopeDispose, watch } from 'vue'
import { call, createResource } from 'frappe-ui'

const API = '/api/method/missionsit.api.web'

// Settings and the signed-in user, shared by every page.
export const site = createResource({ url: `${API}.get_site`, auto: true })

export function pageResource(method, params) {
  const resource = createResource({ url: `${API}.${method}`, params, auto: true })
  readOnPull(resource)
  return resource
}

// The one thing that a page is about, by the *name* in its address: *missing* is true when it is not on the
// site. The address can change to another one while the page stays, so *name* is a function.
export function useOne(method, name) {
  const resource = pageResource(method, { name: name() })
  watch(name, (now) => resource.submit({ name: now }))
  return { resource, missing: computed(() => resource.error?.exc_type === 'DoesNotExistError') }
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
