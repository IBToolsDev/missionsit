<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The sections of a tab, a row or a dialog, in the columns the DocType gives them.
import { computed, ref, watch } from 'vue'
import FormField from '@/components/form/FormField.vue'
import { holds } from '@/form/model'

const props = defineProps({
  model: { type: Object, required: true },
  sections: { type: Array, required: true },
  row: { type: Object, default: null },
  table: { type: String, default: null },
  // Without the cards around each section, as inside a row or a dialog.
  plain: { type: Boolean, default: false },
})

const COLUMNS = { 1: '', 2: 'md:grid-cols-2', 3: 'md:grid-cols-3' }
const WIDE = ['Table', 'Table MultiSelect', 'Text Editor', 'HTML Editor', 'HTML', 'Small Text', 'Text', 'Long Text', 'Code', 'Geolocation']

const shown = computed(() =>
  props.sections
    .filter((section) => props.model.isSectionOpen(section, props.row, props.table))
    .map((section) => {
      const columns = section.columns
        .map((column) => column.filter((df) => !props.model.stateOf(df, props.row, props.table).hidden))
        .filter((column) => column.length)
      return { ...section, columns, grid: COLUMNS[Math.min(columns.length, 3)] }
    }),
)

// A collapsible section starts closed, unless its own rule opens it.
const folded = ref({})
const isFolded = (section) => {
  const df = section.df
  if (!df?.collapsible || !df.label) return false
  return folded.value[section.key] ?? !(df.collapsible_depends_on && holds(df.collapsible_depends_on, props.row || props.model.doc, props.model.doc, false))
}
const toggle = (section) => (folded.value = { ...folded.value, [section.key]: !isFolded(section) })

// What is missing must be in sight.
watch(
  () => Object.keys(props.model.errors),
  (paths) => {
    for (const section of props.sections) {
      if (section.columns.flat().some((df) => paths.some((path) => path === df.fieldname || path.startsWith(`${df.fieldname}:`)))) {
        folded.value = { ...folded.value, [section.key]: false }
      }
    }
  },
)
defineExpose({ unfold: (key) => (folded.value = { ...folded.value, [key]: false }) })
</script>

<template>
  <div :class="plain ? 'space-y-5' : 'space-y-4'">
    <section v-for="section in shown" :key="section.key" :class="!plain && 'rounded-6 border border-ink/10 bg-white p-4 sm:p-6'">
      <template v-if="section.df?.label">
        <h2 :class="plain ? 'text-sm font-semibold text-ink' : 'heading t-h4'">
          <button v-if="section.df.collapsible" type="button" class="flex w-full items-center gap-2 text-left" :aria-expanded="!isFolded(section)" @click="toggle(section)">
            <span class="lucide-chevron-right size-4 shrink-0 text-ink-soft transition-transform motion-reduce:transition-none" :class="!isFolded(section) && 'rotate-90'" aria-hidden="true" />
            {{ section.df.label }}
          </button>
          <template v-else>{{ section.df.label }}</template>
        </h2>
        <p v-if="section.df.description && !isFolded(section)" class="mt-1 max-w-[65ch] text-sm text-ink-soft">{{ section.df.description }}</p>
      </template>
      <div v-show="!isFolded(section)" class="grid gap-x-8 gap-y-5" :class="[section.grid, section.df?.label && 'mt-4']">
        <div v-for="(column, i) in section.columns" :key="i" class="min-w-0 space-y-5">
          <FormField
            v-for="df in column"
            :key="df.fieldname"
            :model="model"
            :df="df"
            :row="row"
            :table="table"
            :class="section.columns.length === 1 && !WIDE.includes(df.fieldtype) && 'max-w-xl'"
          />
        </div>
      </div>
    </section>
  </div>
</template>
