<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// A campaign at its own address: what it is for, how far it is, its news and who matches the gifts.
import PageState from '@/components/PageState.vue'
import PhotoCard from '@/components/PhotoCard.vue'
import ProfileLink from '@/components/ProfileLink.vue'
import GoalBar from '@/components/GoalBar.vue'
import { useOne } from '@/data'
import { usePageTitle } from '@/layouts/pageTitle'
import NotFound from '@/pages/NotFound.vue'
import { day, daysLeft, links, money, plural } from '@/utils'
import { __ } from '@/translation'

const props = defineProps({ name: { type: String, required: true } })
const { resource: campaign, missing } = useOne('get_campaign', () => props.name)
usePageTitle(() => (missing.value ? __('Page not found') : campaign.data?.campaign_name))

// Out of 100, so that a half match reads right in a currency without cents too.
const terms = (m) => [money(m.match_ratio * 100, m.currency, true), money(100, m.currency), money(m.cap, m.currency, true)]
const isAhead = (m) => new Date(`${m.starts_on}T00:00:00`) > new Date()
</script>

<template>
  <NotFound v-if="missing" />
  <div v-else class="page pt-12">
    <PageState :resource="campaign" v-slot="{ data }">
      <p class="text-sm text-ink-soft">{{ __(data.campaign_type || 'Campaign') }}</p>
      <h1 class="heading t-h1 mt-1 max-w-3xl">{{ data.campaign_name }}</h1>
      <ProfileLink v-if="data.profile" class="mt-4" :profile="data.profile" />

      <!-- On a phone the goal and the button come before the news. -->
      <div class="mt-8 grid gap-10 lg:grid-cols-[minmax(0,1fr)_20rem] lg:gap-12">
        <aside class="grid content-start gap-6 lg:col-start-2 lg:row-start-1">
          <section class="rounded-6 border border-ink/10 p-5" :aria-label="__('Goal')">
            <p v-if="data.has_ended" class="mb-4 font-semibold text-ink">{{ __('This campaign has ended') }}</p>
            <GoalBar :raised="data.amount_raised" :goal="data.goal_amount" />
            <p v-if="!data.has_ended && daysLeft(data.end_date)" class="mt-3 text-sm text-ink-soft">
              <span class="font-medium text-ink">{{ daysLeft(data.end_date) }}</span>, {{ __('until {0}', [day(data.end_date)]) }}
            </p>
            <a
              v-if="data.gift_page"
              :href="links.give(data.gift_page, data.name)"
              class="mt-5 flex justify-center rounded-full bg-harvest px-4 py-2.5 text-sm font-semibold text-white hover:bg-harvest-dark"
            >
              {{ __('Give') }}
            </a>
            <p v-else-if="!data.has_ended" class="mt-4 text-sm text-ink-soft">{{ __('To give to this campaign, contact the office.') }}</p>
          </section>

          <section v-if="data.matches.length" class="rounded-6 bg-harvest-tint/70 p-5" aria-labelledby="matches">
            <h2 id="matches" class="heading t-h4">{{ __('Matching gifts') }}</h2>
            <ul class="mt-4 grid gap-5">
              <li v-for="m in data.matches" :key="m.name">
                <p class="font-semibold text-ink">{{ m.matcher_name }}</p>
                <p class="mb-2 mt-0.5 text-sm text-ink-soft">
                  {{ __('{0} for every {1} given, up to {2}', terms(m)) }}<template v-if="isAhead(m)">, {{ __('from {0}', [day(m.starts_on)]) }}</template>
                </p>
                <GoalBar matched :raised="m.matched_so_far" :goal="m.cap" :currency="m.currency || ''" />
              </li>
            </ul>
          </section>
        </aside>

        <div class="min-w-0 lg:col-start-1 lg:row-start-1">
          <div v-if="data.description" class="prose-ink mb-12" v-html="data.description" />

          <section v-if="data.updates.length" class="mb-12" aria-labelledby="news">
            <h2 id="news" class="heading t-h2">{{ __('News') }}</h2>
            <article v-for="u in data.updates" :key="u.name" class="mt-6 border-t border-ink/10 pt-6">
              <time class="text-sm text-ink-soft" :datetime="u.date">{{ day(u.date) }}</time>
              <h3 class="heading t-h3 mt-1">{{ u.title }}</h3>
              <img v-if="u.image" :src="u.image" alt="" class="mt-4 max-h-96 max-w-full rounded-6 object-cover" loading="lazy" />
              <div v-if="u.content" class="prose-ink mt-3" v-html="u.content" />
            </article>
          </section>

          <section v-if="data.galleries.length" aria-labelledby="photos">
            <h2 id="photos" class="heading t-h2">{{ __('Photos') }}</h2>
            <div class="mt-5 grid items-start gap-5 sm:grid-cols-2">
              <PhotoCard
                v-for="g in data.galleries"
                :key="g.name"
                :to="`/galleries/${encodeURIComponent(g.name)}`"
                :title="g.title"
                :image="g.image"
                :text="plural(g.photo_count, __('1 photo'), __('{0} photos'))"
                :date="g.date || ''"
              />
            </div>
          </section>
        </div>
      </div>
    </PageState>
  </div>
</template>
