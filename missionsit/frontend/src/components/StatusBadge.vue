<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// A record's status, coloured by whether it is going well, waiting on someone, or over.
import { computed } from 'vue'

const props = defineProps({ value: { type: String, required: true } })

const GOOD = ['Accepted', 'Active', 'Answered', 'Approved', 'Arrived', 'Completed', 'Confirmed', 'Delivered', 'Done', 'Giving', 'Invited', 'Met', 'On Field', 'Open', 'Paid', 'Published', 'Received', 'Sent', 'Thanked', 'Verified', 'Visited']
const WAITING = ['Considering', 'Draft', 'Expiring', 'Needs Review', 'New', 'On Hold', 'Paused', 'Pending', 'Pending Review', 'Planned', 'Planning', 'Promised', 'Requested', 'Scheduled', 'Submitted', 'Under Review', 'Unverified', 'Waiting', 'Waitlist']
const BAD = ['Bounced', 'Denied', 'Expired', 'Failed', 'Lapsed', 'Overdue', 'Urgent']

const tone = computed(() => {
  if (GOOD.includes(props.value)) return 'bg-sage-tint text-sage'
  if (WAITING.includes(props.value)) return 'bg-harvest-tint text-[#7A5A12]'
  if (BAD.includes(props.value)) return 'bg-[#FBEAEA] text-[#A12F2F]'
  return 'bg-mist text-ink-soft'
})
</script>

<template>
  <span class="inline-block whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-medium" :class="tone">{{ __(value) }}</span>
</template>
