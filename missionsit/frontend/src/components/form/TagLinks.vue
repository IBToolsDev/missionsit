<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// Several links in one field, as tags.
import { computed, useId } from 'vue'
import LinkField from '@/components/form/LinkField.vue'
import { __ } from '@/translation'

const props = defineProps({ model: { type: Object, required: true }, df: { type: Object, required: true }, readOnly: { type: Boolean, default: false } })
const id = useId()
const link = computed(() => props.model.fieldsOf(props.df.fieldname).find((df) => df.fieldtype === 'Link'))
const rows = computed(() => props.model.doc[props.df.fieldname] || [])
function add(name) {
  if (!rows.value.some((row) => row[link.value.fieldname] === name)) props.model.addRow(props.df.fieldname, { [link.value.fieldname]: name })
}
</script>

<template>
  <div>
    <ul v-if="rows.length" class="mb-2 flex flex-wrap gap-2">
      <li v-for="row in rows" :key="row.name" class="inline-flex items-center gap-1 rounded-full bg-airmail-tint py-1 pl-3 text-sm text-airmail" :class="readOnly ? 'pr-3' : 'pr-1'">
        {{ model.titleOf(link.options, row[link.fieldname]) }}
        <button v-if="!readOnly" type="button" class="grid size-6 place-items-center rounded-full hover:bg-white" :aria-label="__('Remove {0}', [model.titleOf(link.options, row[link.fieldname])])" @click="model.removeRow(df.fieldname, row)">
          <span class="lucide-x size-3.5" aria-hidden="true" />
        </button>
      </li>
    </ul>
    <LinkField v-if="!readOnly" :id="id" class="max-w-xl" :model="model" :df="link" :table="df.fieldname" pick-only :label="df.label" @pick="add" />
  </div>
</template>
