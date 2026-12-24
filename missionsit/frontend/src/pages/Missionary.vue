<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
import { computed, ref, watch } from 'vue'
import { Avatar } from 'frappe-ui'
import GoalBar from '@/components/GoalBar.vue'
import PageState from '@/components/PageState.vue'
import PhotoCard from '@/components/PhotoCard.vue'
import PrayerCard from '@/components/PrayerCard.vue'
import UpdatesForm from '@/components/UpdatesForm.vue'
import { pageResource, site } from '@/data'
import { usePageTitle } from '@/layouts/pageTitle'
import { useIsMobile } from '@/layouts/useIsMobile'
import { day, links, plural } from '@/utils'
import { __ } from '@/translation'

const props = defineProps({ slug: { type: String, required: true } })
const isMobile = useIsMobile()
const res = pageResource('get_missionary', { slug: props.slug })
// Moving from one profile to another reuses this page, so fetch the new one.
watch(
  () => props.slug,
  (slug) => {
    opened.value = []
    res.submit({ slug })
  },
)
const profile = computed(() => res.data?.profile)
usePageTitle(() => profile.value?.display_name)
const first = computed(() => profile.value?.display_name.split(' ')[0] || '')
const praying = computed(() => (res.data?.prayers || []).filter((r) => !r.answered))
const answered = computed(() => (res.data?.prayers || []).filter((r) => r.answered))

// What the missionary shares from the field. The newest show first, the others when someone asks.
const few = computed(() => (isMobile.value ? 2 : 4))
const opened = ref([])
const shared = computed(() =>
  [
    {
      id: 'stories',
      title: __('Stories from the field'),
      more: __('Show every story'),
      cards: (res.data?.stories || []).map((s) => ({ ...s, to: `/stories/${encodeURIComponent(s.name)}`, text: s.summary })),
    },
    {
      id: 'photos',
      title: __('Photos'),
      more: __('Show every album'),
      cards: (res.data?.galleries || []).map((g) => ({
        ...g,
        to: `/galleries/${encodeURIComponent(g.name)}`,
        text: plural(g.photo_count, __('1 photo'), __('{0} photos')),
      })),
    },
  ].filter((section) => section.cards.length),
)
</script>

<template>
  <div class="page pt-2 md:pt-10">
    <!-- On a phone the header has the back button. -->
    <RouterLink v-if="!isMobile" to="/missionaries" class="inline-flex items-center gap-1 text-sm font-medium text-ink-soft hover:text-airmail">
      <span class="lucide-chevron-left size-4" aria-hidden="true" />{{ __('All missionaries') }}
    </RouterLink>

    <PageState :resource="res" v-slot="{ data }">
      <div class="mt-6 grid gap-12 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <article>
          <div class="flex flex-wrap items-center gap-5">
            <img v-if="profile.image" :src="profile.image" alt="" class="size-24 rounded-full object-cover" />
            <Avatar v-else :label="profile.display_name" size="3xl" />
            <div>
              <h1 class="heading t-h1">{{ profile.display_name }}</h1>
              <p v-if="profile.headline" class="mt-1 t-lead text-ink-soft">{{ profile.headline }}</p>
              <p class="mt-2 flex flex-wrap gap-x-4 text-sm">
                <span v-if="profile.field_country" class="inline-flex items-center gap-1 font-medium text-airmail">
                  <span class="lucide-map-pin size-4" aria-hidden="true" />{{ profile.field_country }}
                </span>
                <span v-if="profile.status" class="text-ink-soft">{{ __(profile.status) }}</span>
              </p>
            </div>
          </div>
          <p v-if="profile.summary" class="mt-8 max-w-[65ch] t-lead leading-8 text-ink">{{ profile.summary }}</p>
          <div v-if="profile.bio" class="prose-ink mt-6" v-html="profile.bio" />

          <section v-for="s in shared" :key="s.id" class="mt-12" :aria-labelledby="s.id">
            <h2 :id="s.id" class="heading t-h2">{{ s.title }}</h2>
            <div class="mt-5 grid items-start gap-5 sm:grid-cols-2">
              <PhotoCard
                v-for="c in opened.includes(s.id) ? s.cards : s.cards.slice(0, few)"
                :key="c.name"
                :to="c.to"
                :title="c.title"
                :image="c.image || ''"
                :text="c.text || ''"
                :date="c.date || ''"
              />
            </div>
            <button
              v-if="s.cards.length > few"
              type="button"
              class="mt-4 text-sm font-semibold text-airmail hover:underline"
              :aria-expanded="opened.includes(s.id)"
              @click="opened = opened.includes(s.id) ? opened.filter((id) => id !== s.id) : [...opened, s.id]"
            >
              {{ opened.includes(s.id) ? __('Show less') : s.more }}
            </button>
          </section>

          <section v-if="data.prayers?.length" class="mt-12" aria-labelledby="pray-for">
            <div class="flex flex-wrap items-end justify-between gap-3">
              <h2 id="pray-for" class="heading t-h2">{{ __('Pray for {0}', [first]) }}</h2>
              <RouterLink to="/prayer-wall" class="text-sm font-semibold text-airmail hover:underline">{{ __('The whole Prayer Wall') }}</RouterLink>
            </div>
            <div v-if="praying.length" class="mt-5 grid gap-5 sm:grid-cols-2">
              <PrayerCard v-for="r in praying" :key="r.name" :request="r" :show-who="false" />
            </div>
            <template v-if="answered.length">
              <h3 class="heading t-h4 mt-8 text-sage">{{ __('Answered') }}</h3>
              <div class="mt-3 grid gap-5 sm:grid-cols-2">
                <PrayerCard v-for="r in answered" :key="r.name" :request="r" :show-who="false" />
              </div>
            </template>
          </section>

          <section v-if="data.endorsements?.length" class="mt-12" aria-labelledby="endorsements">
            <h2 id="endorsements" class="heading t-h2">{{ __('What others say about {0}', [first]) }}</h2>
            <div class="mt-5 grid gap-5 sm:grid-cols-2">
              <figure v-for="e in data.endorsements" :key="e.name" class="flex flex-col rounded-6 border border-ink/10 p-5">
                <blockquote class="whitespace-pre-line text-[15px] leading-7 text-ink">{{ e.quote }}</blockquote>
                <figcaption class="mt-auto flex items-center gap-2.5 pt-5 text-sm leading-5">
                  <img v-if="e.photo" :src="e.photo" alt="" class="size-8 shrink-0 rounded-full object-cover" loading="lazy" />
                  <Avatar v-else :label="e.endorser_name" size="md" class="shrink-0" />
                  <span class="min-w-0">
                    <span class="block font-semibold text-ink">{{ e.endorser_name }}</span>
                    <span class="block text-ink-soft">{{ [e.endorser_role, e.church].filter(Boolean).join(', ') }}</span>
                  </span>
                </figcaption>
              </figure>
            </div>
          </section>
        </article>

        <aside class="grid content-start gap-6">
          <section v-for="p in data.pages" :key="p.name" class="rounded-6 border border-ink/10 p-5">
            <h2 class="heading t-h4">{{ p.title }}</h2>
            <GoalBar class="mt-4" :raised="p.raised" :goal="p.goal_amount" :currency="p.currency" />
            <template v-if="site.data?.enable_donations !== false">
              <a
                :href="links.give(p.slug)"
                class="mt-5 flex justify-center rounded-full bg-harvest px-4 py-2.5 text-sm font-semibold text-white hover:bg-harvest-dark"
              >
                {{ __('Give to {0}', [first]) }}
              </a>
              <p v-if="p.allow_recurring" class="mt-2 text-center text-xs text-ink-soft">{{ __('Monthly giving is available.') }}</p>
            </template>
          </section>
          <section v-if="data.trips.length" class="rounded-6 bg-mist p-5">
            <h2 class="heading t-h4">{{ __('Go with {0}', [first]) }}</h2>
            <ul class="mt-3 grid gap-3">
              <li v-for="t in data.trips" :key="t.name">
                <RouterLink :to="{ path: '/trips', hash: `#${encodeURIComponent(t.name)}` }" class="block hover:text-airmail">
                  <span class="font-semibold">{{ t.name }}</span>
                  <span class="block text-sm text-ink-soft">{{ t.destination }}, {{ day(t.start_date) }}</span>
                </RouterLink>
              </li>
            </ul>
          </section>
          <UpdatesForm v-if="site.data?.enable_subscriptions" :key="profile.slug" :missionary="profile.slug" :name="first" />
          <RouterLink
            v-if="site.data?.enable_contact_form"
            :to="{ path: '/contact', query: { to: profile.slug } }"
            class="flex items-center justify-center gap-2 rounded-full border border-ink/15 px-4 py-2.5 text-sm font-semibold hover:border-airmail hover:text-airmail"
          >
            <span class="lucide-mail size-4" aria-hidden="true" />{{ __('Write to {0}', [first]) }}
          </RouterLink>
        </aside>
      </div>
    </PageState>
  </div>
</template>
