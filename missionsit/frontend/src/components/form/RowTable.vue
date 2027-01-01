<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The rows of a table: each a line of its main fields, which opens to all of them.
import { computed, nextTick, ref, watch } from 'vue'
import FormLayout from '@/components/form/FormLayout.vue'
import ReadValue from '@/components/form/ReadValue.vue'
import { layoutOf } from '@/form/model'
import { session } from '@/form/session'
import { __ } from '@/translation'

const props = defineProps({
  model: { type: Object, required: true },
  df: { type: Object, required: true },
  readOnly: { type: Boolean, default: false },
})
const COLUMNS = 4
const NOT_IN_A_LINE = ['Section Break', 'Column Break', 'Tab Break', 'HTML', 'Button', 'Geolocation', 'Table', 'Code']

const table = computed(() => props.df.fieldname)
const fields = computed(() => props.model.fieldsOf(table.value))
const rows = computed(() => props.model.doc[table.value] || [])
const columns = computed(() => {
  const plain = fields.value.filter((df) => !NOT_IN_A_LINE.includes(df.fieldtype) && !props.model.prop(df, 'hidden', table.value))
  const listed = plain.filter((df) => df.in_list_view)
  return (listed.length ? listed : plain).slice(0, COLUMNS)
})
const sections = computed(() => layoutOf(fields.value).flatMap((tab) => tab.sections))
const currencyOf = (df, row) => row[df.options] || props.model.doc[df.options] || session.data?.currency

const opened = ref(null)
const root = ref(null)
const toggle = (row) => (opened.value = opened.value === row.name ? null : row.name)
async function add() {
  const row = props.model.addRow(table.value)
  opened.value = row.name
  await nextTick()
  root.value?.querySelector('[data-row-form] input, [data-row-form] select, [data-row-form] textarea')?.focus()
}
function copy(row) {
  const { name, idx, ...values } = row
  opened.value = props.model.addRow(table.value, JSON.parse(JSON.stringify(values))).name
}
const hasProblem = (row) => Object.keys(props.model.errors).some((path) => path.startsWith(`${table.value}:${row.name}:`))
watch(
  () => rows.value.find(hasProblem)?.name,
  (name) => name && (opened.value = name),
)
const tool = 'grid size-8 place-items-center rounded-4 text-ink-soft hover:bg-mist hover:text-ink disabled:opacity-30'
</script>

<template>
  <div ref="root">
    <div v-if="rows.length" class="rounded-4 border border-ink/15">
      <div class="hidden gap-3 rounded-t-4 border-b border-ink/10 bg-mist/60 px-3 py-2 text-xs font-medium text-ink-soft sm:flex">
        <span class="w-6 shrink-0">{{ __('No.') }}</span>
        <span v-for="c in columns" :key="c.fieldname" class="min-w-0 flex-1 truncate">{{ c.label }}</span>
        <span class="w-4 shrink-0" />
      </div>
      <ol>
        <li v-for="(row, i) in rows" :key="row.name" class="border-b border-ink/10 last:border-b-0">
          <button
            type="button"
            class="flex w-full items-start gap-3 px-3 py-2.5 text-left text-sm hover:bg-mist/60 sm:items-center"
            :class="hasProblem(row) && 'bg-[#FBEAEA]'"
            :aria-expanded="opened === row.name"
            @click="toggle(row)"
          >
            <span class="w-6 shrink-0 tabular-nums text-ink-soft">{{ i + 1 }}</span>
            <span class="grid min-w-0 flex-1 gap-1 sm:flex sm:gap-3">
              <span v-for="(c, n) in columns" :key="c.fieldname" class="min-w-0 flex-1" :class="n ? 'text-ink-soft' : 'font-medium text-ink'">
                <ReadValue :model="model" :df="c" :row="row" :currency="currencyOf(c, row)" short />
              </span>
            </span>
            <span class="lucide-chevron-down size-4 shrink-0 text-ink-soft transition-transform motion-reduce:transition-none" :class="opened === row.name && 'rotate-180'" aria-hidden="true" />
          </button>
          <div v-if="opened === row.name" data-row-form class="border-t border-ink/10 bg-mist/30 p-4">
            <FormLayout :model="model" :sections="sections" :row="row" :table="table" plain />
            <div v-if="!readOnly" class="mt-4 flex flex-wrap items-center gap-1 border-t border-ink/10 pt-3">
              <button type="button" :class="tool" :disabled="i === 0" :aria-label="__('Move up')" @click="model.moveRow(table, row, -1)"><span class="lucide-arrow-up size-4" aria-hidden="true" /></button>
              <button type="button" :class="tool" :disabled="i === rows.length - 1" :aria-label="__('Move down')" @click="model.moveRow(table, row, 1)"><span class="lucide-arrow-down size-4" aria-hidden="true" /></button>
              <button type="button" :class="tool" :aria-label="__('Duplicate')" @click="copy(row)"><span class="lucide-copy size-4" aria-hidden="true" /></button>
              <button type="button" class="ml-auto inline-flex items-center gap-1.5 rounded-4 px-3 py-1.5 text-sm font-medium text-[#B3261E] hover:bg-[#FBEAEA]" @click="model.removeRow(table, row)">
                <span class="lucide-trash-2 size-4" aria-hidden="true" />{{ __('Remove') }}
              </button>
            </div>
          </div>
        </li>
      </ol>
    </div>
    <p v-else class="rounded-4 border border-dashed border-ink/15 px-4 py-4 text-sm text-ink-soft">{{ __('None yet.') }}</p>
    <button v-if="!readOnly" type="button" class="mt-2 inline-flex items-center gap-1.5 rounded-full border border-ink/15 bg-white px-3.5 py-1.5 text-sm font-medium hover:border-airmail hover:text-airmail" @click="add">
      <span class="lucide-plus size-4" aria-hidden="true" />{{ __('Add a row') }}
    </button>
  </div>
</template>
