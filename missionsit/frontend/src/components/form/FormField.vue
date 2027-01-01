<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// One field of a form: its label, the control for its type or its value when it is read-only, and its help.
import { computed, defineAsyncComponent, onMounted, ref, useId } from 'vue'
import FileField from '@/components/form/FileField.vue'
import LinkField from '@/components/form/LinkField.vue'
import ReadValue from '@/components/form/ReadValue.vue'
import RowTable from '@/components/form/RowTable.vue'
import TagLinks from '@/components/form/TagLinks.vue'
import { isLink } from '@/form/model'
import { openDeskLink } from '@/form/places'
import { session } from '@/form/session'
import { __ } from '@/translation'

// Each of these brings a library of its own, so it loads only on a form that has one to fill in.
const RichText = defineAsyncComponent(() => import('@/components/form/RichText.vue'))
const PlaceField = defineAsyncComponent(() => import('@/components/form/PlaceField.vue'))

const props = defineProps({
  model: { type: Object, required: true },
  df: { type: Object, required: true },
  row: { type: Object, default: null },
  table: { type: String, default: null },
})

const id = useId()
const own = computed(() => props.row || props.model.doc)
const value = computed(() => own.value[props.df.fieldname])
const state = computed(() => props.model.stateOf(props.df, props.row, props.table))
const path = computed(() => props.model.errorPath(props.df.fieldname, props.row, props.table))
const hasError = computed(() => Boolean(props.model.errors[path.value]))
const label = computed(() => props.model.prop(props.df, 'label', props.table))
const help = computed(() => props.model.prop(props.df, 'description', props.table))
const set = (given) => props.model.set(props.df.fieldname, given, props.row, props.table)

const type = computed(() => props.df.fieldtype)
const isNumber = computed(() => ['Currency', 'Float', 'Int', 'Percent'].includes(type.value))
const isLong = computed(() => ['Small Text', 'Text', 'Long Text', 'Code', 'JSON'].includes(type.value))
const isRich = computed(() => ['Text Editor', 'HTML Editor'].includes(type.value))
// A label points at one control; these have several, or none.
const isGroup = computed(() => ['Table', 'Table MultiSelect', 'Geolocation', 'Rating', 'Attach', 'Attach Image', 'Text Editor', 'HTML Editor'].includes(type.value))

const choices = computed(() => String(props.model.prop(props.df, 'options', props.table) || '').split('\n'))
const hasBlank = computed(() => choices.value.includes(''))
// A value that is no longer offered stays as it is until someone changes it.
const offered = computed(() => {
  const list = choices.value.filter(Boolean)
  return value.value && !list.includes(String(value.value)) ? [value.value, ...list] : list
})
const inputType = computed(() => (type.value === 'Data' && { Email: 'email', Phone: 'tel', URL: 'url' }[props.df.options]) || 'text')
const currency = computed(() => own.value[props.df.options] || props.model.doc[props.df.options] || session.data?.currency)
const stars = computed(() => Number(props.df.options) || 5)
const lit = computed(() => Math.round(Number(value.value || 0) * stars.value))

const pad = (time) => String(time || '').replace(/^(\d):/, '0$1:')
const asInput = computed(() => {
  if (!value.value) return ''
  if (type.value === 'Datetime') return String(value.value).slice(0, 16).replace(' ', 'T')
  return type.value === 'Time' ? pad(value.value).slice(0, 5) : String(value.value).slice(0, 10)
})
const setMoment = (given) => set(given ? (type.value === 'Datetime' ? `${given.replace('T', ' ')}:00` : type.value === 'Time' ? `${given}:00` : given) : null)
const setNumber = (given) => set(given === '' ? null : type.value === 'Int' ? Math.round(Number(given)) : Number(given))
const MOMENTS = { Date: 'date', Datetime: 'datetime-local', Time: 'time' }

// The letter editor takes the place of a letter's table of blocks (form/letterEditor.js).
const isLetter = computed(() => !props.row && props.model.letterField === props.df.fieldname)
// What a desk script draws in an HTML field goes in an element that it keeps.
const drawn = ref(null)
onMounted(() => {
  if (type.value !== 'HTML' && !isLetter.value) return
  const own = props.model.elementOf?.(props.df.fieldname)
  if (!own) return
  // Links to the desk are of no use to an account without it.
  if (!own.childNodes.length && props.df.options && (session.data?.has_desk || !props.df.options.includes('/desk/'))) own.innerHTML = props.df.options
  drawn.value.append(own)
})
function follow(event) {
  const href = event.target.closest?.('a')?.getAttribute('href')
  if (href && openDeskLink(href)) event.preventDefault()
}
</script>

<template>
  <div v-if="!state.hidden" :data-field="row ? undefined : df.fieldname">
    <div v-if="type === 'HTML'" ref="drawn" class="desk-html" @click="follow" />

    <div v-else-if="isLetter" ref="drawn" class="letter-form" />

    <label v-else-if="type === 'Check' && !state.readOnly" class="flex items-start gap-2.5">
      <input
        type="checkbox"
        class="mt-0.5 size-[18px] shrink-0 rounded border-ink/30 text-airmail focus:ring-airmail"
        :checked="Boolean(Number(value))"
        :aria-describedby="help ? `${id}-help` : undefined"
        @change="set($event.target.checked ? 1 : 0)"
      />
      <span>
        <span class="text-[15px] font-medium text-ink">{{ label }}</span>
        <span v-if="help" :id="`${id}-help`" class="mt-0.5 block text-sm text-ink-soft">{{ help }}</span>
      </span>
    </label>

    <div v-else :role="isGroup && !state.readOnly ? 'group' : undefined" :aria-labelledby="isGroup ? `${id}-label` : undefined">
      <component
        :is="isGroup || state.readOnly ? 'p' : 'label'"
        v-if="label"
        :id="`${id}-label`"
        :for="isGroup || state.readOnly ? undefined : id"
        class="mb-1.5 block text-sm"
        :class="[state.readOnly ? 'text-ink-soft' : 'font-medium text-ink', hasError && '!text-[#B3261E]']"
      >
        {{ label }}<span v-if="state.reqd" class="text-[#B3261E]" aria-hidden="true">&nbsp;*</span>
      </component>

      <RowTable v-if="type === 'Table'" :model="model" :df="df" :read-only="state.readOnly" />
      <TagLinks v-else-if="type === 'Table MultiSelect'" :model="model" :df="df" :read-only="state.readOnly" />
      <PlaceField v-else-if="type === 'Geolocation'" :value="value" :read-only="state.readOnly" @change="set" />
      <ReadValue v-else-if="state.readOnly" :model="model" :df="df" :row="row" :currency="currency" />
      <LinkField v-else-if="isLink(df)" :id="id" :model="model" :df="df" :row="row" :table="table" :is-required="state.reqd" :has-error="hasError" />
      <FileField v-else-if="type === 'Attach' || type === 'Attach Image'" :model="model" :df="df" :value="value" :label="label" @change="set" />
      <RichText v-else-if="isRich" :value="value" :label="label" @change="set" />
      <select
        v-else-if="type === 'Select'"
        :id="id"
        class="field pr-9"
        :value="value ?? ''"
        :required="state.reqd"
        :aria-invalid="hasError || undefined"
        :aria-describedby="help ? `${id}-help` : undefined"
        @change="set($event.target.value || null)"
      >
        <option v-if="hasBlank || !value" value="" :disabled="!hasBlank && state.reqd">{{ hasBlank ? '' : __('Choose one') }}</option>
        <option v-for="choice in offered" :key="choice" :value="choice">{{ __(choice) }}</option>
      </select>
      <div v-else-if="isNumber" class="flex items-stretch">
        <span v-if="type === 'Currency'" class="grid place-items-center rounded-l-4 border border-r-0 border-ink/15 bg-mist px-3 text-sm text-ink-soft">{{ currency }}</span>
        <input
          :id="id"
          type="number"
          class="field tabular-nums"
          :class="[type === 'Currency' && 'rounded-l-none', type === 'Percent' && 'rounded-r-none']"
          inputmode="decimal"
          :step="type === 'Int' ? 1 : 'any'"
          :min="df.non_negative ? 0 : undefined"
          :value="value"
          :placeholder="df.placeholder"
          :required="state.reqd"
          :aria-invalid="hasError || undefined"
          :aria-describedby="help ? `${id}-help` : undefined"
          @change="setNumber($event.target.value)"
        />
        <span v-if="type === 'Percent'" class="grid place-items-center rounded-r-4 border border-l-0 border-ink/15 bg-mist px-3 text-sm text-ink-soft">%</span>
      </div>
      <input
        v-else-if="MOMENTS[type]"
        :id="id"
        :type="MOMENTS[type]"
        class="field"
        :value="asInput"
        :required="state.reqd"
        :aria-invalid="hasError || undefined"
        :aria-describedby="help ? `${id}-help` : undefined"
        @change="setMoment($event.target.value)"
      />
      <textarea
        v-else-if="isLong"
        :id="id"
        class="field grow-with-text"
        :class="type === 'Code' && 'font-mono text-sm'"
        rows="3"
        :value="value"
        :placeholder="df.placeholder"
        :maxlength="df.length || undefined"
        :required="state.reqd"
        :aria-invalid="hasError || undefined"
        :aria-describedby="help ? `${id}-help` : undefined"
        @input="set($event.target.value)"
      />
      <div v-else-if="type === 'Rating'" class="flex items-center gap-1">
        <button
          v-for="n in stars"
          :key="n"
          type="button"
          class="rounded p-0.5"
          :aria-label="__('{0} of {1}', [n, stars])"
          :aria-pressed="n === lit"
          @click="set(n === lit ? 0 : n / stars)"
        >
          <span class="lucide-star block size-6" :class="n <= lit ? 'text-harvest' : 'text-ink/20'" aria-hidden="true" />
        </button>
      </div>
      <div v-else-if="type === 'Color'" class="flex items-center gap-2">
        <input :id="id" type="color" class="h-9 w-14 rounded-4 border border-ink/15 bg-white p-1" :value="value || '#ffffff'" @change="set($event.target.value)" />
        <span class="text-sm text-ink-soft">{{ value || __('None') }}</span>
        <button v-if="value" type="button" class="text-sm font-medium text-airmail hover:underline" @click="set(null)">{{ __('Clear') }}</button>
      </div>
      <input
        v-else
        :id="id"
        :type="inputType"
        class="field"
        :value="value"
        :placeholder="df.placeholder"
        :maxlength="df.length || 140"
        :required="state.reqd"
        :aria-invalid="hasError || undefined"
        :aria-describedby="help ? `${id}-help` : undefined"
        @input="set($event.target.value)"
      />

      <p v-if="hasError" class="mt-1 text-sm text-[#B3261E]">{{ __('This is required.') }}</p>
      <p v-if="help && !state.readOnly" :id="`${id}-help`" class="mt-1 max-w-[65ch] text-sm text-ink-soft">{{ help }}</p>
    </div>
  </div>
</template>
