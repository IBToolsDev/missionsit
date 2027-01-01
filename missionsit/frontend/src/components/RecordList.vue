<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// One list of a module: the records the member may read, newest first. A Home opens it with filters, which
// show above the rows and can be cleared.
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { createResource } from 'frappe-ui'
import Drawing from '@/components/Drawing.vue'
import Loading from '@/components/Loading.vue'
import PortalHeading from '@/components/PortalHeading.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import { readOnPull } from '@/data'
import { listQuery, newRoute, queryFilters, recordPath } from '@/portal'
import { day, plural } from '@/utils'
import { __, lang } from '@/translation'

const props = defineProps({ module: { type: Object, required: true }, doctype: { type: String, required: true } })
const route = useRoute()
const router = useRouter()

const search = ref('')
const rows = ref([])
const total = ref(null)
const records = createResource({ url: '/api/method/missionsit.api.portal.get_records' })

// Answers can come back out of order while someone types; only the last one asked for counts.
let asked = 0
async function load(more = false) {
  const turn = ++asked
  const data = await records.submit({
    doctype: props.doctype,
    search: search.value || undefined,
    start: more ? rows.value.length : 0,
    filters: queryFilters(route.query),
  })
  if (turn !== asked) return
  rows.value = more ? [...rows.value, ...data.rows] : data.rows
  if (!more) total.value = data.total
}
// The page shows an error itself.
const show = (more) => load(more).catch(() => {})
readOnPull({ reload: () => load() })

let timer
watch(search, () => {
  clearTimeout(timer)
  timer = setTimeout(() => show(), 300)
})
watch(() => route.query.filters, () => route.query.type === props.doctype && show(), { immediate: true })

const own = computed(() => props.module.doctypes.find((d) => d.doctype === props.doctype))
const title = computed(() => own.value?.label || records.data?.label || __('List'))
const filters = computed(() => records.data?.filters || [])
// The module's lists in the sections of its menu, for the drop-down that stands in for the sidebar.
const sections = computed(() => {
  const found = new Map()
  for (const d of props.module.doctypes) found.set(d.section, [...(found.get(d.section) || []), d])
  return [...found]
})
function pick(doctype) {
  const list = props.module.doctypes.find((d) => d.doctype === doctype)
  router.push({ path: route.path, query: listQuery(doctype, list?.filters) })
}
const clear = () => router.replace({ query: { type: props.doctype } })
// A new record starts with what the list is filtered by, such as its trip.
const openNew = computed(() => {
  if (!(own.value || records.data)?.can_create) return null
  return newRoute(props.module.slug, props.doctype, JSON.parse(queryFilters(route.query) || '{}'))
})

// The status gets a column of its own look; the rest are read as they are.
const columns = computed(() => records.data?.columns || [])
const isStatus = (c) => c.fieldtype === 'Select' && /status$/.test(c.fieldname)
const titleOf = (row) => row[records.data?.title_field] || row.name
const cell = (c, row) => {
  if (c.fieldtype === 'Date') return day(row[c.fieldname])
  if (c.fieldtype === 'Datetime') return day(row[c.fieldname])
  if (c.fieldtype === 'Check') return row[c.fieldname] ? __('Yes') : ''
  if (c.fieldtype === 'Select') return __(row[c.fieldname]) ?? ''
  return row[c.fieldname] ?? ''
}
const pathOf = (row) => recordPath(props.module.slug, props.doctype, row.name)
// On a phone a record's columns share one line under its name.
const summary = (row) =>
  [...columns.value.filter((c) => !isStatus(c)).map((c) => cell(c, row)), __('updated {0}', [day(row.modified)])].filter((v) => v !== '').join(' · ')
const statusOf = (row) => row[columns.value.find(isStatus)?.fieldname]
</script>

<template>
  <div>
    <PortalHeading :module="module" :title="title">
      <template v-if="total !== null" #note>{{ plural(total, __('1 record'), __('{0} records')) }}</template>
      <RouterLink v-if="openNew" :to="openNew" class="inline-flex items-center gap-1.5 rounded-full bg-airmail px-4 py-2 text-sm font-semibold text-white hover:bg-airmail-dark">
        <span class="lucide-plus size-4" aria-hidden="true" />{{ __('New') }}
      </RouterLink>
    </PortalHeading>

    <div class="mt-5 flex flex-wrap items-center gap-3">
      <label class="flex w-full items-center gap-2 rounded-full border border-ink/15 bg-white px-4 py-2 focus-within:border-airmail sm:w-72">
        <span class="lucide-search size-4 shrink-0 text-ink-soft" aria-hidden="true" />
        <span class="sr-only">{{ __('Search') }}</span>
        <input v-model="search" type="search" :placeholder="__('Search by name')" class="w-full border-0 bg-transparent p-0 text-[15px] focus:outline-none focus:ring-0" />
      </label>
      <label v-if="module.doctypes.length > 1" class="w-full sm:w-auto lg:hidden">
        <span class="sr-only">{{ __('{0} lists', [module.title]) }}</span>
        <select :value="own ? doctype : ''" class="w-full rounded-full border border-ink/15 bg-white py-2 pl-4 pr-9 text-[15px]" @change="pick($event.target.value)">
          <option v-if="!own" value="" disabled>{{ title }}</option>
          <optgroup v-for="[section, lists] in sections" :key="section" :label="section || module.title">
            <option v-for="d in lists" :key="d.doctype" :value="d.doctype">{{ d.label }}</option>
          </optgroup>
        </select>
      </label>
      <ul v-if="filters.length" class="flex flex-wrap items-center gap-2" :aria-label="__('Filters')">
        <li v-for="f in filters" :key="f.label" class="rounded-full bg-airmail-tint px-3 py-1.5 text-sm text-airmail">
          {{ f.label }}: <span class="font-semibold">{{ f.text }}</span>
        </li>
        <li>
          <button type="button" class="inline-flex items-center gap-1 rounded-full px-2 py-1.5 text-sm font-medium text-ink-soft hover:text-airmail" @click="clear">
            <span class="lucide-x size-4" aria-hidden="true" />{{ __('Show all') }}
          </button>
        </li>
      </ul>
    </div>

    <div v-if="records.error" class="mt-6">
      <p class="text-[#C33A3A]">{{ records.error.messages?.[0] || records.error.message }}</p>
      <button type="button" class="mt-3 rounded-full border border-ink/15 px-4 py-2 text-sm font-medium hover:border-airmail" @click="show()">{{ __('Try again') }}</button>
    </div>
    <Loading v-else-if="records.loading && !rows.length" />
    <div v-else-if="!rows.length" class="mt-5 rounded-6 border border-dashed border-ink/15 px-6 py-12 text-center">
      <Drawing name="folder" />
      <p class="mt-5 text-ink-soft">
        {{ search ? __('Nothing matches that name.') : filters.length ? __('Nothing matches these filters.') : __('Nothing here yet.') }}
      </p>
    </div>

    <template v-else>
      <ul class="mt-5 overflow-hidden rounded-6 border border-ink/10 bg-white md:hidden">
        <li v-for="row in rows" :key="row.name" class="border-b border-ink/10 last:border-b-0">
          <RouterLink :to="pathOf(row)" class="flex min-h-14 items-center gap-3 px-4 py-3">
            <span class="min-w-0 flex-1">
              <span class="block truncate font-semibold text-ink">{{ titleOf(row) }}</span>
              <span class="block truncate text-sm text-ink-soft">{{ summary(row) }}</span>
            </span>
            <StatusBadge v-if="statusOf(row)" :value="statusOf(row)" />
            <span class="lucide-chevron-right size-4 shrink-0 text-ink-soft" aria-hidden="true" />
          </RouterLink>
        </li>
      </ul>
      <div class="mt-5 hidden overflow-x-auto rounded-6 border border-ink/10 bg-white md:block">
        <table class="w-full min-w-[36rem] text-left text-sm">
          <thead class="border-b border-ink/10 bg-mist/60 text-ink-soft">
            <tr>
              <th class="px-4 py-2.5 font-medium">{{ __('Name') }}</th>
              <th v-for="c in columns" :key="c.fieldname" class="px-3 py-2.5 font-medium">{{ c.label }}</th>
              <th class="px-4 py-2.5 text-right font-medium">{{ __('Updated') }}</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in rows" :key="row.name" class="cursor-pointer border-b border-ink/10 last:border-b-0 hover:bg-mist/60" @click="router.push(pathOf(row))">
              <td class="px-4 py-3">
                <RouterLink :to="pathOf(row)" class="font-semibold text-ink hover:text-airmail" @click.stop>{{ titleOf(row) }}</RouterLink>
              </td>
              <td v-for="c in columns" :key="c.fieldname" class="px-3 py-3 text-ink-soft">
                <StatusBadge v-if="isStatus(c) && row[c.fieldname]" :value="row[c.fieldname]" />
                <template v-else>{{ cell(c, row) }}</template>
              </td>
              <td class="whitespace-nowrap px-4 py-3 text-right tabular-nums text-ink-soft">{{ day(row.modified) }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="mt-4 flex items-center gap-4">
        <button
          v-if="records.data?.more"
          type="button"
          class="rounded-full border border-ink/15 px-4 py-2 text-sm font-medium hover:border-airmail"
          :disabled="records.loading"
          @click="show(true)"
        >
          {{ records.loading ? __('Loading…') : __('Show more') }}
        </button>
        <p v-if="total > rows.length" class="text-sm text-ink-soft">{{ __('{0} of {1} shown', [rows.length.toLocaleString(lang), total.toLocaleString(lang)]) }}</p>
      </div>
    </template>
  </div>
</template>
