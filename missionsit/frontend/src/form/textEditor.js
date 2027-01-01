// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// Formatted text, in the editor the desk uses (Quill) with the desk's formats, so text written in one opens in
// the other with nothing lost. It follows Frappe's own control (controls/text_editor.js).
import Quill from 'quill'
import ImageResize from 'frappe-quill-image-resize'
import MagicUrl from 'quill-magic-url'
import 'quill/dist/quill.snow.css'
import { __ } from '@/translation'

const SIZES = [false, '8px', '9px', '10px', '11px', '12px', '13px', '14px', '15px', '16px', '18px', '20px', '22px', '24px', '32px', '36px', '40px', '48px', '54px', '64px', '96px', '128px']
const TABLE_ACTIONS = {
  'insert-table': ['insertTable', __('Insert Table')],
  'insert-row-above': ['insertRowAbove', __('Insert Row Above')],
  'insert-row-below': ['insertRowBelow', __('Insert Row Below')],
  'insert-column-right': ['insertColumnRight', __('Insert Column Right')],
  'insert-column-left': ['insertColumnLeft', __('Insert Column Left')],
  'delete-row': ['deleteRow', __('Delete Row')],
  'delete-column': ['deleteColumn', __('Delete Column')],
  'delete-table': ['deleteTable', __('Delete Table')],
}

Quill.register('modules/imageResize', ImageResize.default || ImageResize)
Quill.register('modules/magicUrl', MagicUrl.default || MagicUrl)

const Embed = Quill.import('blots/embed')
class BreakBlot extends Embed {}
BreakBlot.blotName = 'Break'
BreakBlot.tagName = 'br'
Quill.register(BreakBlot)

const CodeBlockContainer = Quill.import('formats/code-block-container')
CodeBlockContainer.tagName = 'PRE'
Quill.register(CodeBlockContainer, true)

// A picture keeps the size and place that someone gave it.
const Image = Quill.import('formats/image')
class SizedImage extends Image {
  static create(value) {
    const node = super.create(value.src || value)
    for (const name of ['style', 'align', 'src']) if (value[name]) node.setAttribute(name, value[name])
    return node
  }
  static value(node) {
    return { align: node.align, style: node.style.cssText, src: node.getAttribute('src') }
  }
}
Quill.register(SizedImage, true)

// Size, colour and alignment are kept as styles, which an email or a print keeps too.
const Size = Quill.import('attributors/style/size')
Size.whitelist = SIZES
for (const name of ['size', 'background', 'color', 'font', 'align', 'direction']) Quill.register(Quill.import(`attributors/style/${name}`), true)
Quill.register(Quill.import('attributors/class/direction'), true)

const Table = Quill.import('formats/table-container')
const createTable = Table.create.bind(Table)
Table.create = (value) => {
  const node = createTable(value)
  node.classList.add('table', 'table-bordered')
  return node
}
Quill.register(Table, true)

const TOOLBAR = [
  [{ header: [1, 2, 3, 4, 5, 6, false] }],
  [{ size: SIZES }],
  ['bold', 'italic', 'underline', 'strike', 'clean'],
  [{ color: [] }, { background: [] }],
  ['blockquote', 'code-block'],
  [{ direction: 'rtl' }],
  ['link', 'image'],
  [{ list: 'ordered' }, { list: 'bullet' }, { list: 'check' }],
  [{ align: [] }],
  [{ indent: '-1' }, { indent: '+1' }],
  [{ table: Object.keys(TABLE_ACTIONS) }],
]

function tableAction(action) {
  const table = this.quill.getModule('table')
  if (action === 'insert-table') table.insertTable(2, 2)
  else table[TABLE_ACTIONS[action]?.[0]]?.()
  if (action !== 'delete-row') table.balanceTables()
}

// Quill writes a bulleted list as a numbered one with a mark on it, which is lost outside the editor.
function withBullets(html) {
  const box = document.createElement('div')
  box.innerHTML = html
  for (const first of box.querySelectorAll('ol li[data-list=bullet]:first-child')) {
    const list = document.createElement('ul')
    list.append(...first.parentNode.children)
    const old = first.closest('ol')
    if (old) old.replaceWith(list)
    else box.querySelector('ol:empty')?.replaceWith(list)
  }
  return box.innerHTML
}

/** An editor in *parent*: { quill, get, set }. *label* names it for a screen reader. */
export function makeTextEditor(parent, { value = '', readOnly = false, label = '', placeholder = __('Type something...') } = {}) {
  const box = document.createElement('div')
  parent.append(box)
  const quill = new Quill(box, {
    theme: 'snow',
    readOnly,
    bounds: box,
    placeholder,
    modules: {
      toolbar: { container: TOOLBAR, handlers: { table: tableAction } },
      table: true,
      imageResize: {},
      magicUrl: {
        globalRegularExpression: /(https?:\/\/|www\.)[\w.-]+\.[\w.-]+([/?#]\S*)?/gi,
        urlRegularExpression: /(https?:\/\/|www\.)[\w.-]+\.[\w.-]+([/?#]\S*)?/i,
        normalizeUrlOptions: { stripWWW: false, removeTrailingSlash: false },
      },
    },
  })
  if (label) quill.root.setAttribute('aria-label', label)
  for (const item of parent.querySelectorAll('.ql-table .ql-picker-item')) item.textContent = TABLE_ACTIONS[item.dataset.value]?.[1] || ''
  const caption = parent.querySelector('.ql-table .ql-picker-label')
  if (caption) caption.prepend(__('Table'))

  const set = (html) => (html ? quill.setContents(quill.clipboard.convert({ html, text: '' }), 'api') : quill.setText('', 'api'))
  const get = () => {
    if (!quill.getText().trim() && !quill.root.querySelector('img, table, iframe')) return ''
    return `<div class="ql-editor read-mode">${withBullets(quill.root.innerHTML.replace(/(\s)(\s)/g, ' &nbsp;'))}</div>`
  }
  set(value)
  quill.history?.clear()
  return { quill, get, set }
}
