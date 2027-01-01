<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// One record, or a new one, in the tabs and sections of its desk form. Whoever may change it edits it here; for
// anyone else the same tabs show its values. The desk's own form scripts run with it (form/deskScripts.js), so
// the buttons, filters and fields filled in are the same as on the desk.
import { computed, getCurrentInstance, markRaw, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef } from 'vue'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import { Dropdown, toast } from 'frappe-ui'
import FormDialogs from '@/components/form/FormDialogs.vue'
import FormLayout from '@/components/form/FormLayout.vue'
import RecordNotes from '@/components/form/RecordNotes.vue'
import RelatedRecords from '@/components/form/RelatedRecords.vue'
import PageState from '@/components/PageState.vue'
import PortalHeading from '@/components/PortalHeading.vue'
import StatusBadge from '@/components/StatusBadge.vue'
import { loadPortalModules, readOnPull } from '@/data'
import { leave, loadScripts, makeFrm, runEvent, start } from '@/form/deskScripts'
import { confirm } from '@/form/dialogs'
import { createModel, layoutOf } from '@/form/model'
import { openDeskLink } from '@/form/places'
import { ask, messageOf, showError } from '@/form/request'
import { loadSession } from '@/form/session'
import { usePageTitle } from '@/layouts/pageTitle'
import { findModule, recordPath } from '@/portal'
import { day } from '@/utils'
import { __ } from '@/translation'

const props = defineProps({
  module: { type: String, required: true },
  doctype: { type: String, required: true },
  // None on a new record.
  name: { type: String, default: null },
})
const { appContext } = getCurrentInstance()
const route = useRoute()
const router = useRouter()
loadPortalModules()

const RELATED = '__related'
const resource = reactive({ data: null, loading: true, error: null, reload: () => load() })
const model = shallowRef(null)
const frm = shallowRef(null)
const ui = reactive({ buttons: [], notes: [], progress: [], touched: false })
const related = ref(null)
const tab = ref(null)
// How often the record was drawn anew: what scripts draw in a form belongs to one drawing of it.
const drawing = ref(0)
const isSaving = ref(false)
const problem = ref('')

async function load() {
  resource.loading = true
  resource.error = null
  try {
    const [payload] = await Promise.all([
      ask('missionsit.api.portal_forms.get_form', props.name ? { doctype: props.doctype, name: props.name } : { doctype: props.doctype, copy_of: route.query.copy_of, values: route.query.values }),
      loadSession(),
    ])
    await loadScripts(props.doctype)
    await show(payload)
    if (!props.name && route.query.values) await model.value.fillFromLinks()
  } catch (error) {
    resource.error = error
  }
  resource.loading = false
}

// Draw the record as the server last gave it.
async function show(payload) {
  const made = createModel({
    doctype: payload.doctype,
    fields: payload.fields,
    tables: payload.tables,
    doc: payload.doc,
    titles: payload.titles,
    canWrite: payload.can.write,
    isNew: !payload.name,
    letterField: payload.letter_field,
  })
  const page = { isDirty: () => made.isNew || isChanged(), save, reload: load, show: reveal, press }
  const desk = makeFrm(made, payload, ui, page, appContext)
  made.elementOf = (fieldname) => desk.get_field(fieldname)?.$wrapper[0]
  if (frm.value) leave(frm.value)
  ui.touched = false
  problem.value = ''
  model.value = markRaw(made)
  frm.value = markRaw(desk)
  drawing.value++
  resource.data = payload
  if (!tabs.value.some((t) => t.key === tab.value)) tab.value = tabs.value[0]?.key
  if (payload.name) readRelated()
  await start(desk)
}

async function readRelated() {
  try {
    related.value = await ask('missionsit.api.portal_forms.get_related', { doctype: props.doctype, name: props.name })
  } catch (error) {
    showError(error)
  }
}
onMounted(load)
readOnPull({ reload: () => (isChanged() ? undefined : load()) })

// --- Tabs ---

const layout = computed(() => (model.value ? layoutOf(model.value.fields) : []))
const tabs = computed(() => {
  const open = layout.value.filter((t) => model.value.isTabOpen(t)).map((t) => ({ ...t, label: t.label || __('Details') }))
  if (related.value?.connections.length) open.push({ key: RELATED, label: __('Connections') })
  return open
})
const openTab = computed(() => tabs.value.find((t) => t.key === tab.value) || tabs.value[0])
const hasProblem = (t) => {
  const names = new Set((t.sections || []).flatMap((s) => s.columns.flat()).map((df) => df.fieldname))
  return Object.keys(model.value.errors).some((path) => names.has(path.split(':')[0]))
}
function step(event) {
  const by = { ArrowRight: 1, ArrowLeft: -1 }[event.key]
  if (!by) return
  event.preventDefault()
  const at = tabs.value.findIndex((t) => t.key === openTab.value.key)
  tab.value = tabs.value[(at + by + tabs.value.length) % tabs.value.length].key
  nextTick(() => event.currentTarget?.querySelector?.('[aria-selected="true"]')?.focus())
}

const sheet = ref(null)
/** Open the tab of a field and bring the field into view. */
async function reveal(fieldname) {
  // The letter editor shows some fields itself.
  const place = model.value.moved.has(fieldname) ? model.value.letterField : fieldname
  const home = layout.value.find((t) => t.sections.some((s) => s.columns.flat().some((df) => df.fieldname === place)))
  if (!home) return
  tab.value = home.key
  await nextTick()
  const section = home.sections.find((s) => s.columns.flat().some((df) => df.fieldname === place))
  sheet.value?.unfold(section.key)
  await nextTick()
  const find = (name) => document.querySelector(`[data-field="${CSS.escape(name)}"]`)
  const field = find(fieldname) || find(place)
  field?.scrollIntoView({ block: 'center' })
  field?.querySelector('input, select, textarea, button, [contenteditable]')?.focus({ preventScroll: true })
}

// --- Saving ---

const isChanged = () => Boolean(model.value) && !isGone && (ui.touched || Object.keys(model.value.changes()).length > 0)
const changed = computed(() => Boolean(model.value) && (ui.touched || Object.keys(model.value.changes()).length > 0))
let isGone = false

const stopped = (message) => Object.assign(new Error(message), { isShown: true })

async function save() {
  if (isSaving.value) throw stopped('Saving already')
  problem.value = ''
  await runEvent(frm.value, 'validate')
  await runEvent(frm.value, 'before_save')
  const missing = model.value.findMissing()
  if (missing.length) {
    const labels = [...new Set(missing.map(({ df }) => df.label))]
    problem.value = __('Fill in: {0}', [labels.join(', ')])
    await reveal(missing[0].table || missing[0].df.fieldname)
    throw stopped(problem.value)
  }
  isSaving.value = true
  let saved
  try {
    saved = await ask(
      'missionsit.api.portal_forms.save',
      { doctype: props.doctype, values: model.value.toSave(), name: props.name || undefined, modified: props.name ? model.value.doc.modified : undefined },
      'POST',
    )
  } catch (error) {
    problem.value = messageOf(error)
    error.isShown = true
    throw error
  } finally {
    isSaving.value = false
  }
  toast.success(__('Saved'))
  if (saved.is_out_of_reach) return goToList()
  if (!props.name) {
    isGone = true
    return router.replace(recordPath(props.module, props.doctype, saved.name))
  }
  // A DocType that takes its name from a field can have a new one now.
  if (saved.name !== props.name) {
    isGone = true
    return router.replace(recordPath(props.module, props.doctype, saved.name))
  }
  await show(saved)
  await runEvent(frm.value, 'after_save')
}
const saveNow = () => save().catch(showError)
async function press(action) {
  try {
    await action()
  } catch (error) {
    console.error(error)
    showError(error)
  }
}

function onKey(event) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 's' && model.value?.canWrite) {
    event.preventDefault()
    // The field being typed in gives its value when it loses focus.
    document.activeElement?.blur?.()
    if (model.value.isNew || changed.value) saveNow()
  }
}
const warn = (event) => isChanged() && event.preventDefault()
onMounted(() => {
  window.addEventListener('keydown', onKey)
  window.addEventListener('beforeunload', warn)
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
  window.removeEventListener('beforeunload', warn)
  frm.value && leave(frm.value)
})
const mayLeave = () => !isChanged() || confirm(__('Leave without saving? What you changed here will be lost.'), { yes: __('Leave'), danger: true })
onBeforeRouteLeave(mayLeave)
onBeforeRouteUpdate(mayLeave)

async function undo() {
  if (!(await confirm(__('Undo everything you changed since the last save?'), { yes: __('Undo changes'), danger: true }))) return
  if (props.name) load()
  else {
    isGone = true
    router.back()
  }
}

// --- The rest of the record's menu ---

const goToList = () => {
  isGone = true
  return router.replace({ path: `/portal/${props.module}`, query: { type: props.doctype } })
}
async function remove() {
  if (!(await confirm(__('Delete {0}? This cannot be undone.', [resource.data.title]), { yes: __('Delete'), danger: true }))) return
  try {
    await ask('frappe.client.delete', { doctype: props.doctype, name: props.name }, 'POST')
  } catch (error) {
    return showError(error)
  }
  toast.success(__('Deleted'))
  goToList()
}
const menu = computed(() => {
  const { can, desk_url: deskUrl, doctype, name } = resource.data || {}
  if (!name) return []
  const print = `/printview?${new URLSearchParams({ doctype, name })}`
  return [
    can.create && { label: __('Duplicate'), icon: 'lucide-copy', onClick: () => router.push({ path: `/portal/${props.module}/${encodeURIComponent(doctype)}/new`, query: { copy_of: name } }) },
    can.print && { label: __('Print'), icon: 'lucide-printer', onClick: () => window.open(print, '_blank', 'noopener') },
    deskUrl && { label: __('Open in desk'), icon: 'lucide-external-link', onClick: () => window.open(deskUrl, '_blank', 'noopener') },
    can.delete && { label: __('Delete'), icon: 'lucide-trash-2', theme: 'red', onClick: remove },
  ].filter(Boolean)
})
const single = computed(() => ui.buttons.filter((b) => !b.group))
const groups = computed(() => {
  const found = new Map()
  for (const b of ui.buttons.filter((button) => button.group)) found.set(b.group, [...(found.get(b.group) || []), { label: b.label, onClick: b.run }])
  return [...found]
})

// --- What the page shows ---

const mod = computed(() => findModule(props.module))
const list = computed(() => ({
  label: mod.value?.doctypes.find((d) => d.doctype === props.doctype)?.label || resource.data?.label || '',
  to: { path: `/portal/${props.module}`, query: { type: props.doctype } },
}))
const title = computed(() => resource.data?.title || (resource.data ? __('Add to {0}', [list.value.label]) : ''))
usePageTitle(title)
const status = computed(() => {
  const df = model.value?.byName.status
  return df?.fieldtype === 'Select' && !model.value.isNew ? model.value.doc.status : null
})
const NOTE = { orange: 'bg-harvest-tint text-[#7A5A12]', yellow: 'bg-harvest-tint text-[#7A5A12]', red: 'bg-[#FBEAEA] text-[#A12F2F]', green: 'bg-sage-tint text-sage' }
function follow(event) {
  const href = event.target.closest?.('a')?.getAttribute('href')
  if (href && openDeskLink(href)) event.preventDefault()
}
const button = 'inline-flex items-center gap-1.5 rounded-full border border-ink/15 bg-white px-4 py-2 text-sm font-medium hover:border-airmail hover:text-airmail'
const primary = 'inline-flex items-center gap-1.5 rounded-full bg-airmail px-4 py-2 text-sm font-semibold text-white hover:bg-airmail-dark disabled:opacity-60'
</script>

<template>
  <div>
    <PageState :resource="resource" v-slot="{ data }">
      <PortalHeading :module="mod" :title="title" :list="list">
        <template v-if="data.name" #note>
          <span class="inline-flex flex-wrap items-center gap-2">
            <StatusBadge v-if="status" :value="status" />
            {{ __('{0}, updated {1}', [data.name, day(data.doc.modified)]) }}
          </span>
        </template>
        <button v-for="b in single" :key="b.label" type="button" :class="b.isPrimary ? primary : button" @click="b.run">{{ b.label }}</button>
        <Dropdown v-for="[label, options] in groups" :key="label" :options="options" align="end">
          <button type="button" :class="button">{{ label }}<span class="lucide-chevron-down size-4" aria-hidden="true" /></button>
        </Dropdown>
        <Dropdown v-if="menu.length" :options="menu" align="end">
          <button type="button" :class="button" :aria-label="__('More')"><span class="lucide-ellipsis size-5" aria-hidden="true" /></button>
        </Dropdown>
      </PortalHeading>

      <div v-if="ui.notes.length || ui.progress.length" class="mt-4 space-y-2">
        <template v-for="(note, i) in ui.notes" :key="i">
          <p v-if="note.text" class="rounded-4 px-4 py-2.5 text-sm" :class="NOTE[note.color] || 'bg-airmail-tint text-airmail'">{{ note.text }}</p>
          <div v-else class="desk-html rounded-4 px-4 py-2.5 text-sm" :class="NOTE[note.color] || 'bg-airmail-tint text-airmail'" @click="follow" v-html="note.html" />
        </template>
        <div v-for="bar in ui.progress" :key="bar.title" class="rounded-6 border border-ink/10 bg-white px-4 py-3">
          <p class="flex flex-wrap justify-between gap-2 text-sm"><span class="font-medium">{{ bar.title }}</span><span class="text-ink-soft">{{ bar.message }}</span></p>
          <div class="mt-2 h-2 overflow-hidden rounded-full bg-mist" role="progressbar" :aria-valuenow="bar.percent" aria-valuemin="0" aria-valuemax="100" :aria-label="bar.title">
            <div class="h-full rounded-full bg-sage" :style="{ width: `${bar.percent}%` }" />
          </div>
        </div>
      </div>

      <div v-if="tabs.length > 1" class="mt-5 flex gap-1 overflow-x-auto border-b border-ink/10" role="tablist" :aria-label="title" @keydown="step">
        <button
          v-for="t in tabs"
          :id="`tab-${t.key}`"
          :key="t.key"
          type="button"
          role="tab"
          :aria-selected="t.key === openTab.key"
          aria-controls="record-sheet"
          :tabindex="t.key === openTab.key ? 0 : -1"
          class="-mb-px flex shrink-0 items-center gap-1.5 border-b-2 px-3 py-2.5 text-[15px] font-medium"
          :class="t.key === openTab.key ? 'border-airmail text-airmail' : 'border-transparent text-ink-soft hover:text-ink'"
          @click="tab = t.key"
        >
          {{ t.label }}<span v-if="hasProblem(t)" class="size-2 rounded-full bg-[#B3261E]" role="img" :aria-label="__('Something is missing')" />
        </button>
      </div>

      <div id="record-sheet" class="mt-4" :role="tabs.length > 1 ? 'tabpanel' : undefined" :aria-labelledby="tabs.length > 1 ? `tab-${openTab?.key}` : undefined">
        <RelatedRecords v-if="openTab?.key === RELATED" :groups="related.connections" :module="module" />
        <FormLayout v-else-if="openTab" ref="sheet" :key="`${openTab.key}-${drawing}`" :model="model" :sections="openTab.sections" />
        <p v-else class="text-ink-soft">{{ __('Nothing here yet.') }}</p>
      </div>

      <div v-if="model.canWrite && (model.isNew || changed || problem)" class="sticky bottom-3 z-10 mt-5 flex flex-wrap items-center gap-3 rounded-6 border border-ink/15 bg-white px-4 py-3 shadow-lg">
        <p class="min-w-0 flex-1 whitespace-pre-line text-sm" :class="problem ? 'text-[#B3261E]' : 'text-ink-soft'" role="status">{{ problem || __('Not saved yet') }}</p>
        <button type="button" class="rounded-full px-3 py-2 text-sm font-medium text-ink-soft hover:text-ink" @click="undo">{{ model.isNew ? __('Cancel') : __('Undo changes') }}</button>
        <button type="button" :class="primary" :disabled="isSaving" @click="saveNow">{{ isSaving ? __('Saving…') : __('Save') }}</button>
      </div>

      <RecordNotes v-if="related && data.name" class="mt-6" :doctype="doctype" :name="data.name" :related="related" :can-write="model.canWrite" @change="readRelated" />
    </PageState>
    <FormDialogs />
  </div>
</template>
