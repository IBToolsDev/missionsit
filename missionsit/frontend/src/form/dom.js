// This source code is freely given for the sake of the gospel (Matthew 10:8)
// and is licensed under MIT No Attribution (MIT-0).

// The few jQuery calls that the desk's form scripts use to draw in a form, without jQuery.

class Elements extends Array {
  each(fn) {
    for (const el of this) fn.call(el, el)
    return this
  }
  html(markup) {
    return markup === undefined ? this[0]?.innerHTML : this.each((el) => (el.innerHTML = markup))
  }
  text(value) {
    return value === undefined ? this[0]?.textContent : this.each((el) => (el.textContent = value))
  }
  attr(name, value) {
    return value === undefined ? this[0]?.getAttribute(name) : this.each((el) => el.setAttribute(name, value))
  }
  empty() {
    return this.html('')
  }
  find(selector) {
    return wrap([...this].flatMap((el) => [...el.querySelectorAll(selector)]))
  }
  children(selector) {
    return wrap([...this].flatMap((el) => [...el.children]).filter((el) => !selector || el.matches(selector)))
  }
  on(type, fn) {
    return this.each((el) => el.addEventListener?.(type, fn))
  }
  append(content) {
    return this.each((el) => el.append(...(content instanceof Elements ? content : [content])))
  }
  appendTo(target) {
    wrap(target).append(this)
    return this
  }
  addClass(names) {
    return this.each((el) => el.classList.add(...names.split(/\s+/).filter(Boolean)))
  }
  removeClass(names) {
    return this.each((el) => el.classList.remove(...names.split(/\s+/).filter(Boolean)))
  }
  toggle(shown) {
    return this.each((el) => (el.style.display = shown ? '' : 'none'))
  }
}

/** jQuery's $() for an element, a list of them, or markup. */
export function wrap(what) {
  if (what instanceof Elements) return what
  let found = Array.isArray(what) ? what : [what]
  if (typeof what === 'string') {
    if (what.trim().startsWith('<')) {
      const box = document.createElement('template')
      box.innerHTML = what.trim()
      found = [...box.content.children]
      // In a dialog, a button without a type would send its form.
      for (const button of box.content.querySelectorAll('button:not([type])')) button.type = 'button'
    } else found = [...document.querySelectorAll(what)]
  }
  return Object.assign(new Elements(), found.filter(Boolean))
}
