<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { Avatar, Dropdown } from 'frappe-ui'
import { signOut } from '@/data'
import { links } from '@/utils'
import { __ } from '@/translation'

const props = defineProps({ user: { type: Object, required: true } })
const router = useRouter()

const options = computed(() => [
  {
    group: props.user.full_name,
    options: [
      { label: __('Member Portal'), icon: 'lucide-heart-handshake', onClick: () => router.push('/portal') },
      { label: __('My Account'), icon: 'lucide-user-round', onClick: () => (window.location.href = links.account) },
      ...(props.user.is_desk_user
        ? [{ label: __('Switch to desk'), icon: 'lucide-layout-grid', onClick: () => (window.location.href = links.desk) }]
        : []),
    ],
  },
  {
    group: __('Session'),
    hideLabel: true,
    options: [{ label: __('Logout'), icon: 'lucide-log-out', onClick: signOut }],
  },
])
</script>

<template>
  <Dropdown :options="options" align="end">
    <template #default="{ open }">
      <button
        type="button"
        class="flex items-center gap-2 rounded-full p-0.5 pr-2 transition-colors hover:bg-mist"
        :class="{ 'bg-mist': open }"
        :aria-label="__('Account menu for {0}', [user.full_name])"
      >
        <Avatar :image="user.image" :label="user.full_name" size="lg" />
        <span class="hidden text-sm font-medium sm:inline">{{ user.first_name }}</span>
        <span class="lucide-chevron-down size-4 text-ink-soft" aria-hidden="true" />
      </button>
    </template>
  </Dropdown>
</template>
