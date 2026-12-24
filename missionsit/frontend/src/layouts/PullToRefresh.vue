<!-- This source code is freely given for the sake of the gospel (Matthew 10:8)
     and is licensed under MIT No Attribution (MIT-0). -->
<script setup>
// On a phone, pull a page down from its top and it reads its data again. A plane circles the globe with
// the finger, and flies on until the answer is there. The globe lies over the page, so nothing on the
// page moves.
import { onMounted, ref } from 'vue'
import { toast } from 'frappe-ui'
import Drawing from '@/components/Drawing.vue'
import { readers } from '@/data'
import { __ } from '@/translation'

// How far down the globe comes before letting go reads the page again, in px. It follows the finger at
// half its speed.
const READY = 64
// A finger that moved less than this, in px, can still turn into a scroll or a swipe.
const UNDECIDED = 6
// The plane flies for at least this long, in ms, so that a fast answer does not make it flash.
const SHORTEST = 900
// And for at most this long, in ms, when no answer comes.
const LONGEST = 10000
// A finger in one of these moves a map, a list or a text, not the page.
const OWN_TOUCH = '.leaflet-container, [role=listbox], input, textarea, select'

const root = ref(null)
const pull = ref(0)
const pulling = ref(false)
const reading = ref(false)
let start = null

onMounted(() => {
  const page = root.value.parentElement
  page.addEventListener('touchstart', begin, { passive: true })
  // Not passive: a pull keeps the browser from scrolling or bouncing the page.
  page.addEventListener('touchmove', move, { passive: false })
})

const place = (event) => ({ x: event.touches[0].clientX, y: event.touches[0].clientY })

function begin(event) {
  const canPull = event.currentTarget.scrollTop <= 0 && event.touches.length === 1 && !reading.value && readers.size > 0 && !event.target.closest(OWN_TOUCH)
  start = canPull ? place(event) : null
  // Not on the page: a touched element that leaves it during a pull is the only one that still hears the finger lift.
  event.target.addEventListener('touchend', letGo)
  event.target.addEventListener('touchcancel', letGo)
}

function move(event) {
  if (!start) return
  const now = place(event)
  const down = now.y - start.y
  const across = Math.abs(now.x - start.x)
  if (!pulling.value) {
    if (Math.max(Math.abs(down), across) < UNDECIDED) return
    // Only a finger that goes down pulls.
    if (down <= across) {
      start = null
      return
    }
    pulling.value = true
  }
  if (event.cancelable) event.preventDefault()
  pull.value = Math.min(Math.max(down / 2, 0), READY * 1.25)
}

async function letGo() {
  start = null
  if (!pulling.value) return
  pulling.value = false
  if (pull.value >= READY) await readAgain()
  pull.value = 0
}

async function readAgain() {
  if (!navigator.onLine) {
    toast.error(__('You are offline.'))
    return
  }
  reading.value = true
  pull.value = READY
  const reads = Promise.allSettled([...readers].map((read) => read()))
  const [results] = await Promise.all([Promise.race([reads, wait(LONGEST)]), wait(SHORTEST)])
  reading.value = false
  if (!results?.every((result) => result.status === 'fulfilled')) toast.error(__('This did not load. Try again.'))
}

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms))
</script>

<template>
  <div ref="root" class="sticky top-0 z-10 h-0" role="status">
    <span
      class="absolute -top-12 left-1/2 -ml-6 grid size-12 place-items-center rounded-full border border-ink/10 bg-white shadow-md"
      :class="{ 'transition-[transform,opacity] duration-200': !pulling }"
      :style="{ transform: `translateY(${pull}px)`, opacity: Math.min(1, pull / 24), '--turn': `${40 + (pull / READY) * 180}deg` }"
    >
      <Drawing name="globe" class="w-9" :class="{ 'is-loading': reading }" />
    </span>
    <span class="sr-only">{{ reading ? __('Loading…') : '' }}</span>
  </div>
</template>
