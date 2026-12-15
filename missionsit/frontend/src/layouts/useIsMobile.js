// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

import { readonly, ref } from 'vue'

// Below Tailwind's md breakpoint (768px) the web app uses the phone layout: a header, the page,
// and a tab bar at the bottom. One listener for the whole app, shared by every caller.
const QUERY = '(max-width: 767.98px)'

const media = window.matchMedia(QUERY)
const isMobile = ref(media.matches)
media.addEventListener('change', (event) => (isMobile.value = event.matches))

export function useIsMobile() {
  return readonly(isMobile)
}
