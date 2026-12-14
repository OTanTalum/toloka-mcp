// Chrome serializes this function into the isolated world of the active tab.
async function scan(terms) {
  if (location.origin !== 'https://toloka.to') return {error:'Відкрийте https://toloka.to/'}
  const pages = []
  for (const query of terms) {
    if (pages.length) await new Promise(resolve => setTimeout(resolve, 1200))
    const url = new URL('/tracker.php', location.origin)
    url.searchParams.set('nm', query)
    const response = await fetch(url, {credentials:'same-origin', mode:'same-origin',
      cache:'no-store', signal:AbortSignal.timeout(15000)})
    if (!response.ok) return {error:'Толока повернула HTTP ' + response.status}
    // A detached template keeps remote markup inert, including images and scripts.
    const template = document.createElement('template')
    template.innerHTML = await response.text()
    const root = template.content
    if (![...root.querySelectorAll('a')].some(a => /Вихід|Вийти/i.test(a.textContent + ' ' + a.title) ||
      /login\.php\?logout=true/.test(a.getAttribute('href')))) {
      return {error:'Не вдалося підтвердити вхід. Перевірте сесію на Толоці.'}
    }
    const found = new Map()
    for (const a of root.querySelectorAll('tr a.genmed[href]')) {
      // Tracker rows use relative links such as t685794. Resolve against the
      // tracker URL, since a detached template has no usable document base.
      let topic
      try { topic = new URL(a.getAttribute('href'), url) } catch { continue }
      if (topic.origin !== location.origin || topic.username || topic.password) continue
      const id = topic.pathname.match(/^\/t([1-9]\d{0,9})\/?$/)?.[1]
      const title = a.textContent.replace(/\s+/g,' ').trim().slice(0,300)
      if (id && title && !found.has(id)) found.set(id,{id,title})
    }
    const text = root.textContent.replace(/\s+/g,' ')
    if (!found.size && !/нічого не знайдено|Пошук дав 0 результат/i.test(text))
      return {error:'Невідома сторінка пошуку. Перевірте запит на Толоці.'}
    const total = Number(text.match(/Пошук дав (\d+)/i)?.[1] ?? Infinity)
    pages.push({query,topics:[...found.values()].slice(0,20),
      limited:found.size > 20 || (found.size > 0 && total > found.size)})
  }
  return {pages}
}
