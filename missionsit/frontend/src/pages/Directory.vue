<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import ChurchMap from '@/components/ChurchMap.vue'
import ChurchSubmit from '@/components/ChurchSubmit.vue'
import { directory, loadDirectory, readOnPull } from '@/data'
import { plural } from '@/utils'
import { __ } from '@/translation'

loadDirectory()
readOnPull(directory)

const churches = computed(() => directory.data?.churches || [])
// ?clusters=off draws plain dots, for checking the map without clustering.
const clustered = useRoute().query.clusters !== 'off'

// Find a church by name: the first few whose names contain what was typed.
const MATCHES = 8
const map = ref(null)
const query = ref('')
const open = ref(false)
const active = ref(0)
const matches = computed(() => {
  const q = query.value.trim().toLowerCase()
  if (q.length < 2) return []
  const found = []
  for (const c of churches.value) {
    if (c.name.toLowerCase().includes(q)) found.push(c)
    if (found.length === MATCHES) break
  }
  return found
})

function pick(church) {
  query.value = church.name
  open.value = false
  map.value?.focus(church)
}

function key(event) {
  if (!matches.value.length) return
  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault()
    open.value = true
    const step = event.key === 'ArrowDown' ? 1 : -1
    active.value = (active.value + step + matches.value.length) % matches.value.length
  } else if (event.key === 'Enter' && open.value) {
    event.preventDefault()
    pick(matches.value[active.value] || matches.value[0])
  } else if (event.key === 'Escape') {
    open.value = false
  }
}

function typed() {
  open.value = true
  active.value = 0
}

// Near me: the browser asks the visitor first, and nothing about where they are leaves it.
const locating = ref(false)
const located = ref('')
function nearMe() {
  located.value = ''
  if (!navigator.geolocation) {
    located.value = __('This browser cannot tell where you are.')
    return
  }
  locating.value = true
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      locating.value = false
      map.value?.flyTo(pos.coords.latitude, pos.coords.longitude, 10)
    },
    () => {
      locating.value = false
      located.value = __('Your location is not available. Allow it in the browser, or search by name.')
    },
    { timeout: 10000, maximumAge: 600000 },
  )
}
</script>

<template>
  <div class="page pt-12">
    <h1 class="heading t-h1">{{ __('Church Directory') }}</h1>
    <p class="t-lead mt-3 max-w-2xl text-ink-soft">
      {{ __('Churches that welcome missionaries, kept up to date by the people who know them. The map shows each church’s name and where it meets.') }}
    </p>
    <p v-if="directory.data" class="mt-2 font-medium text-airmail">
      {{ plural(churches.length, __('1 church on the map'), __('{0} churches on the map')) }}
    </p>

    <div v-if="churches.length" class="mt-8 flex flex-wrap items-start gap-3">
      <div class="relative w-full max-w-md">
        <label for="find-church" class="sr-only">{{ __('Find a church on the map') }}</label>
        <span class="lucide-search pointer-events-none absolute left-3 top-[1.15rem] size-4 -translate-y-1/2 text-ink-soft" aria-hidden="true" />
        <input
          id="find-church"
          v-model="query"
          type="search"
          class="field pl-9"
          :placeholder="__('Find a church by name')"
          autocomplete="off"
          role="combobox"
          aria-autocomplete="list"
          aria-controls="church-matches"
          :aria-expanded="open && matches.length > 0"
          :aria-activedescendant="open && matches.length ? `church-match-${active}` : undefined"
          @input="typed"
          @keydown="key"
          @focus="open = true"
          @blur="open = false"
        />
        <ul
          v-show="open && matches.length"
          id="church-matches"
          role="listbox"
          class="absolute z-10 mt-1 max-h-72 w-full overflow-auto rounded-5 border border-ink/10 bg-white py-1 shadow-lg"
        >
          <li
            v-for="(c, i) in matches"
            :id="`church-match-${i}`"
            :key="`${c.name}-${c.lat}-${c.lng}`"
            role="option"
            :aria-selected="i === active"
            class="flex cursor-pointer items-center gap-2 px-3 py-2 text-sm"
            :class="i === active ? 'bg-airmail-tint text-airmail' : 'text-ink'"
            @mousedown.prevent="pick(c)"
            @mouseenter="active = i"
          >
            <span class="lucide-church size-4 shrink-0 opacity-70" aria-hidden="true" />
            <span class="truncate">{{ c.name }}</span>
          </li>
        </ul>
        <p v-if="query.trim().length > 1 && !matches.length" class="mt-2 text-sm text-ink-soft">
          {{ __('No church by that name on the map.') }} <a href="#submit-title" class="font-semibold text-airmail hover:underline">{{ __('Add it') }}</a>
        </p>
      </div>
      <button type="button" class="chip h-[2.35rem]" :disabled="locating" @click="nearMe">
        <span class="lucide-locate-fixed size-4" aria-hidden="true" />{{ locating ? __('Finding you…') : __('Near me') }}
      </button>
      <p v-if="located" class="w-full text-sm text-ink-soft" role="status">{{ located }}</p>
    </div>

    <ChurchMap ref="map" :class="churches.length ? 'mt-4' : 'mt-8'" :churches="churches" :clustered="clustered" height="min(32rem, 70vh)" />

    <ChurchSubmit class="mt-12" />
  </div>
</template>
