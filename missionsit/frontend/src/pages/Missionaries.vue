<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
import { computed, ref } from 'vue'
import MissionaryList from '@/components/MissionaryList.vue'
import PageState from '@/components/PageState.vue'
import { pageResource, site } from '@/data'
import { links, plural } from '@/utils'
import { __ } from '@/translation'

const list = pageResource('get_missionaries')
const country = ref('')
const query = ref('')

const everyone = computed(() => list.data || [])
const countries = computed(() => [...new Set(everyone.value.map((m) => m.field_country).filter(Boolean))].sort())
const shown = computed(() => {
  const q = query.value.trim().toLowerCase()
  return everyone.value.filter(
    (m) =>
      (!country.value || m.field_country === country.value) &&
      (!q || [m.display_name, m.headline, m.field_country, m.summary].some((v) => String(v || '').toLowerCase().includes(q))),
  )
})
// "12 missionaries, serving in 5 countries." or "3 of 12 missionaries."
const count = computed(() => {
  const all = everyone.value.length
  const who =
    shown.value.length === all
      ? plural(all, __('1 missionary'), __('{0} missionaries'))
      : __('{0} of {1} missionaries', [shown.value.length, all])
  if (country.value || countries.value.length < 2) return __('{0}.', [who])
  return __('{0}, serving in {1}.', [who, plural(countries.value.length, __('1 country'), __('{0} countries'))])
})
// Where a desk user publishes a profile page.
const PROFILES_IN_DESK = `${links.desk}/mit-web-app-missionary-profile-page`
</script>

<template>
  <div class="page pt-12">
    <h1 class="heading t-h1">{{ __('Our missionaries') }}</h1>
    <p class="mt-3 max-w-2xl t-lead text-ink-soft">{{ __('Read where each one serves and what they are working on, then pray for them or give to their support.') }}</p>

    <PageState :resource="list" v-slot="{ data }">
      <template v-if="data.length">
        <div class="mt-8 flex flex-wrap items-center gap-3">
          <label v-if="data.length > 4" class="relative block w-full max-w-xs">
            <span class="sr-only">{{ __('Search missionaries') }}</span>
            <span class="lucide-search pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-soft" aria-hidden="true" />
            <input v-model="query" type="search" class="field pl-9" :placeholder="__('Search by name or place')" />
          </label>
          <div v-if="countries.length > 1" class="flex flex-wrap gap-2" role="group" :aria-label="__('Filter by country')">
            <button v-for="c in ['', ...countries]" :key="c || 'all'" type="button" class="chip" :aria-pressed="country === c" @click="country = c">
              {{ c || __('Everywhere') }}
            </button>
          </div>
        </div>
        <p class="mt-4 text-sm text-ink-soft">
          {{ count }}
        </p>
        <MissionaryList v-if="shown.length" class="mt-4" :missionaries="shown" />
        <p v-else class="mt-8 text-ink-soft">
          {{ __('No one matches.') }}
          <button type="button" class="font-semibold text-airmail hover:underline" @click="(query = ''), (country = '')">{{ __('Show everyone') }}</button>
        </p>
      </template>

      <div v-else class="mt-10 grid gap-6 rounded-7 bg-mist p-6 sm:grid-cols-[auto_1fr] sm:p-8">
        <span class="grid size-14 place-items-center rounded-full bg-white text-airmail" aria-hidden="true">
          <span class="lucide-users size-7" />
        </span>
        <div>
          <h2 class="heading t-h3">{{ __('Missionary profiles are on their way') }}</h2>
          <p class="mt-2 max-w-xl text-ink-soft">
            {{ __('Each missionary appears here once their profile page is published. In the meantime, you can pray with them on the Prayer Wall or give to the work.') }}
          </p>
          <div class="mt-5 flex flex-wrap gap-3">
            <a
              v-if="site.data?.user?.is_desk_user"
              :href="PROFILES_IN_DESK"
              class="inline-flex items-center gap-2 rounded-full bg-airmail px-4 py-2 text-sm font-semibold text-white hover:bg-airmail-dark"
            >
              <span class="lucide-plus size-4" aria-hidden="true" />{{ __('Publish a profile in the desk') }}
            </a>
            <RouterLink to="/prayer-wall" class="rounded-full border border-ink/15 bg-white px-4 py-2 text-sm font-semibold hover:border-airmail hover:text-airmail">{{ __('Prayer Wall') }}</RouterLink>
            <RouterLink to="/give" class="rounded-full border border-ink/15 bg-white px-4 py-2 text-sm font-semibold hover:border-airmail hover:text-airmail">{{ __('Give') }}</RouterLink>
          </div>
          <p v-if="site.data?.user?.is_desk_user" class="mt-4 text-sm text-ink-soft">
            {{ __('Only you see the desk link. To publish, open a Missionary Profile Page, fill in the headline, photo and summary, and tick Is Published. For sample people to try the site with, run the sample data loader (see the README).') }}
          </p>
        </div>
      </div>
    </PageState>
  </div>
</template>
