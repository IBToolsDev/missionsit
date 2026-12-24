<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// One desk module in the portal: a tab for each of its DocTypes the member can read, and a
// list of their records, newest first. Deputation adds the church map above its lists, for
// missionaries seeking support (DeputationChurchMap shows nothing to anyone else).
import { computed, defineAsyncComponent, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { createResource } from 'frappe-ui'
import Drawing from '@/components/Drawing.vue'
import Loading from '@/components/Loading.vue'
import { portalModules, readOnPull } from '@/data'
import { usePageTitle } from '@/layouts/pageTitle'
import { day } from '@/utils'
import { __ } from '@/translation'

// Loaded only on the Deputation page: the map brings Leaflet and its tiles with it.
const DeputationChurchMap = defineAsyncComponent(() => import('@/components/DeputationChurchMap.vue'))

const props = defineProps({ module: { type: String, required: true } })
const route = useRoute()
const router = useRouter()

const mod = computed(() => (portalModules.data || []).find((m) => m.slug === props.module))
usePageTitle(() => mod.value?.title)
const doctype = computed(() => {
  const types = mod.value?.doctypes || []
  return types.find((d) => d.doctype === route.query.type)?.doctype || types[0]?.doctype
})

const search = ref('')
const rows = ref([])
const records = createResource({ url: '/api/method/missionsit.api.portal.get_records' })

async function load(more = false) {
  if (!doctype.value) return
  const data = await records.submit({
    doctype: doctype.value,
    search: search.value || undefined,
    start: more ? rows.value.length : 0,
  })
  rows.value = more ? [...rows.value, ...data.rows] : data.rows
}
readOnPull({ reload: () => load() })

let timer
watch(search, () => {
  clearTimeout(timer)
  timer = setTimeout(() => load(), 300)
})
watch(doctype, () => {
  search.value = ''
  rows.value = []
  load()
}, { immediate: true })

function pick(dt) {
  router.replace({ query: { type: dt } })
}
const titleOf = (row) => row[records.data?.title_field] || row.name
const cell = (c, row) => {
  if (c.fieldtype === 'Date') return day(row[c.fieldname])
  if (c.fieldtype === 'Select') return __(row[c.fieldname]) ?? ''
  return row[c.fieldname] ?? ''
}
const recordPath = (row) => ({ name: 'Record', params: { module: props.module, doctype: doctype.value, name: row.name } })
// A list can name a record that the member may not open, such as a church.
const openRecord = (row) => row.can_open && router.push(recordPath(row))
// On a phone a record's columns share one line under its name.
const summary = (row) =>
  [...(records.data?.columns || []).map((c) => cell(c, row)), __('updated {0}', [day(row.modified)])].filter((v) => v !== '').join(' · ')
</script>

<template>
  <div>
    <Loading v-if="portalModules.loading && !portalModules.data" />
    <div v-else-if="!mod" class="py-10">
      <Drawing name="passport" class="-ml-8 w-24" />
      <h1 class="heading t-h2 mt-6">{{ __('This part of the portal is not open to you') }}</h1>
      <p class="mt-2 text-ink-soft">{{ __('Your account does not have access to it. Ask the office if you think it should.') }}</p>
    </div>
    <template v-else>
      <h1 class="heading t-h1">{{ mod.title }}</h1>

      <DeputationChurchMap v-if="module === 'deputation'" :module="module" />

      <div v-if="mod.doctypes.length > 1" class="mt-5 flex flex-wrap gap-2" role="tablist" :aria-label="__('{0} lists', [mod.title])">
        <button
          v-for="d in mod.doctypes"
          :key="d.doctype"
          type="button"
          role="tab"
          :aria-selected="d.doctype === doctype"
          class="rounded-full border px-3.5 py-1.5 text-sm font-medium"
          :class="d.doctype === doctype ? 'border-airmail bg-airmail text-white' : 'border-ink/15 hover:border-airmail'"
          @click="pick(d.doctype)"
        >
          {{ d.label }}
        </button>
      </div>

      <label class="mt-6 flex max-w-sm items-center gap-2 rounded-4 border border-ink/15 px-3 py-2 focus-within:border-airmail">
        <span class="lucide-search size-4 text-ink-soft" aria-hidden="true" />
        <span class="sr-only">{{ __('Search') }}</span>
        <input v-model="search" type="search" :placeholder="__('Search by name')" class="w-full border-0 bg-transparent p-0 text-[15px] focus:outline-none focus:ring-0" />
      </label>

      <p v-if="records.error" class="mt-6 text-[#C33A3A]">{{ records.error.messages?.[0] || records.error.message }}</p>
      <div v-else class="mt-4">
        <ul class="md:hidden">
          <li v-for="row in rows" :key="row.name" class="border-b border-ink/10">
            <component :is="row.can_open ? 'RouterLink' : 'div'" :to="row.can_open ? recordPath(row) : undefined" class="flex min-h-14 items-center gap-3 py-3">
              <span class="min-w-0 flex-1">
                <span class="block truncate font-semibold text-ink">{{ titleOf(row) }}</span>
                <span class="block truncate text-sm text-ink-soft">{{ summary(row) }}</span>
              </span>
              <span v-if="row.can_open" class="lucide-chevron-right size-4 shrink-0 text-ink-soft" aria-hidden="true" />
            </component>
          </li>
        </ul>
        <div class="hidden overflow-x-auto md:block">
        <table class="w-full min-w-[32rem] text-left text-sm">
          <thead class="border-b border-ink/10 text-ink-soft">
            <tr>
              <th class="py-2 pr-4 font-medium">{{ __('Name') }}</th>
              <th v-for="c in records.data?.columns || []" :key="c.fieldname" class="py-2 pr-4 font-medium">{{ c.label }}</th>
              <th class="py-2 text-right font-medium">{{ __('Updated') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="row in rows"
              :key="row.name"
              class="border-b border-ink/10"
              :class="{ 'cursor-pointer hover:bg-mist': row.can_open }"
              @click="openRecord(row)"
            >
              <td class="py-3 pr-4">
                <RouterLink v-if="row.can_open" :to="recordPath(row)" class="font-semibold text-ink hover:text-airmail" @click.stop>
                  {{ titleOf(row) }}
                </RouterLink>
                <span v-else class="font-semibold text-ink">{{ titleOf(row) }}</span>
              </td>
              <td v-for="c in records.data?.columns || []" :key="c.fieldname" class="py-3 pr-4 text-ink-soft">
                {{ cell(c, row) }}
              </td>
              <td class="py-3 text-right tabular-nums text-ink-soft">{{ day(row.modified) }}</td>
            </tr>
          </tbody>
        </table>
        </div>
        <p v-if="!records.loading && !rows.length && search" class="py-8 text-ink-soft">{{ __('Nothing matches that name.') }}</p>
        <div v-else-if="!records.loading && !rows.length" class="py-12 text-center">
          <Drawing name="folder" />
          <p class="mt-5 text-ink-soft">{{ __('Nothing here yet.') }}</p>
        </div>
        <button
          v-if="records.data?.more"
          type="button"
          class="mt-4 rounded-full border border-ink/15 px-4 py-2 text-sm font-medium hover:border-airmail"
          :disabled="records.loading"
          @click="load(true)"
        >
          {{ records.loading ? __('Loading…') : __('Show more') }}
        </button>
      </div>
    </template>
  </div>
</template>
