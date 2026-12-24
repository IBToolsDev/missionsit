<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// An album of photos from the field, at its own address.
import PageState from '@/components/PageState.vue'
import ProfileLink from '@/components/ProfileLink.vue'
import { useOne } from '@/data'
import { usePageTitle } from '@/layouts/pageTitle'
import NotFound from '@/pages/NotFound.vue'
import { day } from '@/utils'
import { __ } from '@/translation'

const props = defineProps({ name: { type: String, required: true } })
const { resource: gallery, missing } = useOne('get_gallery', () => props.name)
usePageTitle(() => (missing.value ? __('Page not found') : gallery.data?.title))
</script>

<template>
  <NotFound v-if="missing" />
  <article v-else class="page pt-12">
    <PageState :resource="gallery" v-slot="{ data }">
      <h1 class="heading t-h1 max-w-3xl">{{ data.title }}</h1>
      <p class="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-ink-soft">
        <ProfileLink :profile="data.profile" />
        <time v-if="data.date" :datetime="data.date">{{ day(data.date) }}</time>
      </p>
      <p v-if="data.description" class="mt-6 max-w-[65ch] whitespace-pre-line t-lead text-ink-soft">{{ data.description }}</p>
      <ul class="mt-8 grid items-start gap-6 md:grid-cols-2">
        <li v-for="(photo, index) in data.photos" :key="index">
          <figure>
            <img
              :src="photo.image"
              :alt="__('Photo {0} of {1}', [index + 1, data.photos.length])"
              class="h-auto w-full rounded-6 bg-mist"
              :loading="index > 1 ? 'lazy' : 'eager'"
            />
            <figcaption v-if="photo.caption" class="mt-2 text-sm text-ink-soft">{{ photo.caption }}</figcaption>
          </figure>
        </li>
      </ul>
    </PageState>
  </article>
</template>
