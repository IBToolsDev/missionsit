<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// The banners across the top, from Web App > Announcements, while they are current.
import MenuLink from '@/components/MenuLink.vue'
import { site } from '@/data'

const TONES = {
  Notice: { class: 'bg-airmail', icon: 'lucide-megaphone' },
  Urgent: { class: 'bg-[#B32D2D]', icon: 'lucide-triangle-alert' },
  Celebration: { class: 'bg-sage', icon: 'lucide-party-popper' },
}
const tone = (item) => TONES[item.tone] || TONES.Notice
</script>

<template>
  <section v-if="site.data?.announcements?.length" :aria-label="__('Announcements')">
    <div v-for="item in site.data.announcements" :key="item.name" class="border-b border-white/20 text-sm font-medium text-white" :class="tone(item).class">
      <p class="page flex items-start gap-2.5 py-2.5 leading-5 md:justify-center">
        <span :class="tone(item).icon" class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
        <span class="min-w-0 break-words">
          {{ item.message }}
          <MenuLink v-if="item.link_url" :link="{ url: item.link_url }" class="font-semibold underline underline-offset-2">
            {{ item.link_label || __('Find out more') }}
          </MenuLink>
        </span>
      </p>
    </div>
  </section>
</template>
