// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

import { readonly, ref } from 'vue'

// Below Tailwind's md breakpoint (768px) the web app uses the phone layout: a header, the page,
// and a tab bar at the bottom. One listener for the whole app, shared by every caller.
const narrow = window.matchMedia('(max-width: 767.98px)')

// A phone turned sideways can be wider than that. It stays a phone: the other layout would draw the
// page again and lose what someone has typed. The screen counts here and not the window, which the
// on-screen keyboard can shrink.
const touch = window.matchMedia('(pointer: coarse)')
const isPhone = () => narrow.matches || (touch.matches && Math.min(screen.width, screen.height) < 768)

const isMobile = ref(isPhone())
for (const media of [narrow, touch]) media.addEventListener('change', () => (isMobile.value = isPhone()))

export function useIsMobile() {
  return readonly(isMobile)
}
