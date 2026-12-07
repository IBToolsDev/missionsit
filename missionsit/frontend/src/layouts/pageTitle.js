// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

import { computed, onBeforeUnmount, ref, toValue, watchEffect } from 'vue'
import { useRoute } from 'vue-router'
import { site } from '@/data'
import { __ } from '@/translation'

// The title of the page on screen. Most pages are named by their route's meta.title; a page
// about one thing (a missionary, a record) names itself once it has loaded, with usePageTitle.
const named = ref('')

export function usePageTitle(source) {
  watchEffect(() => (named.value = toValue(source) || ''))
  onBeforeUnmount(() => (named.value = ''))
}

export const siteTitle = computed(() => site.data?.title || __('Missions'))

export function useCurrentTitle() {
  const route = useRoute()
  return computed(() => named.value || route.meta.title || '')
}
