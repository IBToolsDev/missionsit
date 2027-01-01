<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// A value that is only read: links open, amounts and dates read as they are written here.
import { computed, ref } from 'vue'
import StatusBadge from '@/components/StatusBadge.vue'
import { isLink } from '@/form/model'
import { recordRoute } from '@/form/places'
import { __, lang } from '@/translation'
import { day, money } from '@/utils'

const props = defineProps({
  model: { type: Object, required: true },
  df: { type: Object, required: true },
  row: { type: Object, default: null },
  currency: { type: String, default: null },
  // As in a cell of a table: on one line, and links do not open.
  short: { type: Boolean, default: false },
})

const value = computed(() => (props.row || props.model.doc)[props.df.fieldname])
const type = computed(() => props.df.fieldtype)
const linked = computed(() => (isLink(props.df) ? props.model.linkedTo(props.df, props.row) : null))
const route = computed(() => (linked.value && !props.short ? recordRoute(linked.value, value.value) : null))
const isStatus = computed(() => type.value === 'Select' && /status$/.test(props.df.fieldname))
const stars = computed(() => Number(props.df.options) || 5)
const lit = computed(() => Math.round(Number(value.value || 0) * stars.value))
const noPicture = ref(false)

const address = computed(() => {
  if (props.short || type.value !== 'Data' || !value.value) return null
  if (props.df.options === 'Email') return `mailto:${value.value}`
  if (props.df.options === 'Phone') return `tel:${String(value.value).replace(/[^\d+]/g, '')}`
  return /^https?:\/\//i.test(value.value) ? value.value : null
})
const shown = computed(() => {
  const given = value.value
  if (given === null || given === undefined || given === '') return ''
  if (linked.value) return props.model.titleOf(linked.value, given)
  switch (type.value) {
    case 'Check':
      return Number(given) ? __('Yes') : __('No')
    case 'Currency':
      return money(given, props.currency)
    case 'Int':
    case 'Float':
      return Number(given).toLocaleString(lang)
    case 'Percent':
      return `${Number(given).toLocaleString(lang)}%`
    case 'Date':
      return day(given)
    case 'Datetime':
      return `${day(given)}, ${String(given).slice(11, 16)}`
    case 'Time':
      return String(given).replace(/:\d\d(\.\d+)?$/, '')
    case 'Select':
      return __(given)
    case 'Text Editor':
    case 'HTML Editor': {
      if (!props.short) return given
      const box = document.createElement('template')
      box.innerHTML = given
      return box.content.textContent
    }
    case 'Attach':
    case 'Attach Image':
      return decodeURIComponent(String(given).split('/').pop())
    default:
      return String(given)
  }
})
</script>

<template>
  <span v-if="short && !isStatus" class="block truncate">{{ type === 'Rating' ? `${lit}/${stars}` : shown }}</span>
  <StatusBadge v-else-if="isStatus && value" :value="value" />
  <div v-else-if="type === 'Text Editor' || type === 'HTML Editor'" class="prose-ink" v-html="shown" />
  <p v-else-if="type === 'Rating'" class="flex gap-1" role="img" :aria-label="__('{0} of {1}', [lit, stars])">
    <span v-for="n in stars" :key="n" class="lucide-star size-5" :class="n <= lit ? 'text-harvest' : 'text-ink/20'" aria-hidden="true" />
  </p>
  <a v-else-if="type === 'Attach' || noPicture" :href="value" target="_blank" rel="noopener" class="break-all text-[15px] font-medium text-airmail hover:underline">{{ shown }}</a>
  <img v-else-if="type === 'Attach Image'" :src="value" alt="" class="max-h-56 rounded-6" @error="noPicture = true" />
  <p v-else-if="type === 'Color'" class="flex items-center gap-2 text-[15px]">
    <span class="size-5 rounded-full border border-ink/15" :style="{ background: value }" aria-hidden="true" />{{ value }}
  </p>
  <RouterLink v-else-if="route" :to="route" class="text-[15px] font-medium text-airmail hover:underline">{{ shown }}</RouterLink>
  <a v-else-if="address" :href="address" :target="address.startsWith('http') ? '_blank' : undefined" rel="noopener noreferrer" class="break-words text-[15px] font-medium text-airmail hover:underline">{{ shown }}</a>
  <p v-else class="whitespace-pre-line break-words text-[15px] text-ink" :class="type === 'Code' && 'font-mono text-sm'">{{ shown }}</p>
</template>
