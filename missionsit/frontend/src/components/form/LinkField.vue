<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// A link to another record: type to search the records the member may choose, by name.
import { computed, ref, watch } from 'vue'
import { newFormRoute, recordRoute } from '@/form/places'
import { ask, messageOf } from '@/form/request'
import { can } from '@/form/session'
import { __ } from '@/translation'

const props = defineProps({
  model: { type: Object, required: true },
  df: { type: Object, required: true },
  row: { type: Object, default: null },
  table: { type: String, default: null },
  id: { type: String, default: undefined },
  isRequired: { type: Boolean, default: false },
  hasError: { type: Boolean, default: false },
  // Instead of setting the field, give what was chosen to the page (TagLinks.vue).
  pickOnly: { type: Boolean, default: false },
  label: { type: String, default: undefined },
})
const emit = defineEmits(['pick'])
const LIMIT = 10

const linked = computed(() => props.model.linkedTo(props.df, props.row))
const value = computed(() => (props.pickOnly ? null : (props.row || props.model.doc)[props.df.fieldname]))
const shown = computed(() => (value.value ? props.model.titleOf(linked.value, value.value) : ''))

const typed = ref('')
const isOpen = ref(false)
const isSearching = ref(false)
const problem = ref('')
const found = ref([])
const at = ref(-1)
watch(shown, (now) => !isOpen.value && (typed.value = now), { immediate: true })

const route = computed(() => value.value && recordRoute(linked.value, value.value))
const canAdd = computed(() => can('create', linked.value))

let asked = 0
let timer
async function search(text) {
  if (!linked.value) return
  const turn = ++asked
  isSearching.value = true
  problem.value = ''
  try {
    const { query, filters } = props.model.linkQuery(props.df, props.row, props.table)
    const rows = await ask('frappe.desk.search.search_link', {
      doctype: linked.value,
      txt: text,
      query,
      filters,
      page_length: LIMIT,
      reference_doctype: props.table ? props.model.byName[props.table].options : props.model.doctype || undefined,
      ignore_user_permissions: props.df.ignore_user_permissions ? 1 : 0,
      link_fieldname: props.df.fieldname,
    })
    if (turn !== asked) return
    found.value = rows || []
    at.value = found.value.length && text ? 0 : -1
  } catch (error) {
    if (turn === asked) problem.value = messageOf(error)
  }
  if (turn === asked) isSearching.value = false
}
function open() {
  if (isOpen.value) return
  isOpen.value = true
  found.value = []
  search('')
}
function type(text) {
  typed.value = text
  isOpen.value = true
  clearTimeout(timer)
  timer = setTimeout(() => search(text), 250)
}
function close() {
  isOpen.value = false
  clearTimeout(timer)
  asked++
  isSearching.value = false
  // An emptied box takes the link away; anything else half typed goes back to what was chosen.
  if (!typed.value.trim() && value.value) choose(null)
  typed.value = shown.value
}
function choose(option) {
  if (option) props.model.learnTitle(linked.value, option.value, option.label)
  if (props.pickOnly) option && emit('pick', option.value)
  else props.model.set(props.df.fieldname, option?.value || null, props.row, props.table)
  isOpen.value = false
  typed.value = props.pickOnly || !option ? '' : props.model.titleOf(linked.value, option.value)
}
function key(event) {
  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault()
    if (!isOpen.value) return open()
    const last = found.value.length - 1
    at.value = event.key === 'ArrowDown' ? Math.min(at.value + 1, last) : Math.max(at.value - 1, 0)
  } else if (event.key === 'Enter') {
    event.preventDefault()
    if (isOpen.value && found.value[at.value]) choose(found.value[at.value])
  } else if (event.key === 'Escape' && isOpen.value) {
    event.stopPropagation()
    typed.value = shown.value
    close()
  }
}
const nameOf = (option) => option.label || option.value
// The details the search adds, without the name again. They come with the match marked up.
const aboutOf = (option) => {
  const box = document.createElement('template')
  box.innerHTML = option.description || ''
  return box.content.textContent.trim()
}
</script>

<template>
  <div class="relative">
    <div class="flex items-center gap-1.5">
      <div class="relative min-w-0 flex-1">
        <input
          :id="id"
          :value="typed"
          type="text"
          role="combobox"
          autocomplete="off"
          class="field pr-9"
          :disabled="!linked"
          :placeholder="!linked ? __('Choose the kind of record first') : pickOnly ? __('Add…') : __('Search by name')"
          :aria-label="label"
          :aria-expanded="isOpen"
          :aria-controls="`${id}-list`"
          :aria-activedescendant="isOpen && at >= 0 ? `${id}-${at}` : undefined"
          :aria-invalid="hasError || undefined"
          :aria-required="isRequired || undefined"
          @focus="open"
          @click="open"
          @input="type($event.target.value)"
          @keydown="key"
          @blur="close"
        />
        <button v-if="value" type="button" tabindex="-1" class="absolute inset-y-0 right-0 grid w-9 place-items-center text-ink-soft hover:text-ink" :aria-label="__('Clear')" @mousedown.prevent="choose(null)">
          <span class="lucide-x size-4" aria-hidden="true" />
        </button>
        <span v-else class="lucide-chevron-down pointer-events-none absolute right-2.5 top-1/2 size-4 -translate-y-1/2 text-ink-soft" aria-hidden="true" />
      </div>
      <RouterLink v-if="route" :to="route" class="grid size-9 shrink-0 place-items-center rounded-4 text-ink-soft hover:bg-mist hover:text-airmail" :aria-label="__('Open {0}', [shown])">
        <span class="lucide-arrow-right size-4" aria-hidden="true" />
      </RouterLink>
    </div>

    <div v-if="isOpen" class="absolute inset-x-0 top-full z-20 mt-1 max-h-72 overflow-y-auto rounded-4 border border-ink/15 bg-white py-1 shadow-lg" @mousedown.prevent>
      <ul :id="`${id}-list`" role="listbox">
        <li
          v-for="(option, i) in found"
          :id="`${id}-${i}`"
          :key="option.value"
          role="option"
          :aria-selected="i === at"
          class="cursor-pointer px-3 py-2"
          :class="i === at && 'bg-airmail-tint'"
          @mousemove="at = i"
          @click="choose(option)"
        >
          <span class="block truncate text-[15px] text-ink">{{ nameOf(option) }}</span>
          <span v-if="aboutOf(option)" class="block truncate text-xs text-ink-soft">{{ aboutOf(option) }}</span>
        </li>
      </ul>
      <p v-if="problem" class="px-3 py-2 text-sm text-[#B3261E]">{{ problem }}</p>
      <p v-else-if="isSearching && !found.length" class="px-3 py-2 text-sm text-ink-soft">{{ __('Loading…') }}</p>
      <p v-else-if="!found.length" class="px-3 py-2 text-sm text-ink-soft">{{ __('Nothing matches.') }}</p>
      <RouterLink v-if="canAdd" :to="newFormRoute(linked)" target="_blank" class="flex items-center gap-2 border-t border-ink/10 px-3 py-2 text-sm font-medium text-airmail hover:bg-mist">
        <span class="lucide-plus size-4" aria-hidden="true" />{{ __('Add a new one in another tab') }}
      </RouterLink>
    </div>
  </div>
</template>
