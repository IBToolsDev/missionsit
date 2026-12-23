<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// A story from the field, at its own address.
import PageState from '@/components/PageState.vue'
import ProfileLink from '@/components/ProfileLink.vue'
import { useOne } from '@/data'
import { usePageTitle } from '@/layouts/pageTitle'
import NotFound from '@/pages/NotFound.vue'
import { day } from '@/utils'
import { __ } from '@/translation'

const props = defineProps({ name: { type: String, required: true } })
const { resource: story, missing } = useOne('get_story', () => props.name)
usePageTitle(() => (missing.value ? __('Page not found') : story.data?.title))
</script>

<template>
  <NotFound v-if="missing" />
  <article v-else class="page pt-12">
    <PageState :resource="story" v-slot="{ data }">
      <h1 class="heading t-h1 max-w-3xl">{{ data.title }}</h1>
      <p class="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-ink-soft">
        <ProfileLink :profile="data.profile" />
        <time v-if="data.date" :datetime="data.date">{{ day(data.date) }}</time>
      </p>
      <p v-if="data.summary" class="mt-6 max-w-[65ch] t-lead text-ink">{{ data.summary }}</p>
      <img v-if="data.image" :src="data.image" alt="" class="mt-8 max-h-[34rem] max-w-full rounded-7 object-cover" />
      <div v-if="data.content" class="prose-ink mt-8" v-html="data.content" />
    </PageState>
  </article>
</template>
