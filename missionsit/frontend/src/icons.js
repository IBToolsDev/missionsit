// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// The desk's icon set, by name. The desk's sidebars and Homes name their icons at runtime, and Tailwind only
// draws the lucide classes written out in the source, so these come from the desk's own file instead.
const SPRITE = '/assets/frappe/icons/lucide/icons.svg'

/** The icon *name* as SVG. *size* is the desk's: xs, sm or md. */
export function iconSvg(name, size = 'sm') {
  const id = encodeURIComponent(name || 'folder')
  return `<svg class="desk-icon desk-icon--${size}" aria-hidden="true"><use href="${SPRITE}#icon-${id}"></use></svg>`
}
