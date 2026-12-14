const el = id => document.getElementById(id)
let payload
el('run').onclick = async () => {
  el('review').hidden = el('done').hidden = true
  el('code').value = ''
  const terms = [...new Set(el('terms').value.split('\n').map(x=>x.trim()).filter(Boolean))]
  if (!terms.length || terms.length>12 || terms.some(x=>x.length>150)) {
    el('status').textContent = 'Потрібно 1–12 запитів до 150 символів кожен.'
    return
  }
  el('run').disabled = true
  el('status').textContent = 'Триває пошук. Залиште це вікно відкритим.'
  try {
    const [tab] = await chrome.tabs.query({active:true,currentWindow:true})
    if (new URL(tab.url).origin !== 'https://toloka.to') throw Error()
    const [{result}] = await chrome.scripting.executeScript({target:{tabId:tab.id},func:scan,args:[terms]})
    if (result.error) { el('status').textContent = result.error; return }
    payload = JSON.stringify(result)
    el('preview').textContent = result.pages.map(p=>p.query+' — '+p.topics.length+
      (p.limited?' (частина результатів)':'')+'\n'+p.topics.map(t=>'№'+t.id+' '+t.title).join('\n')).join('\n\n')
    el('review').hidden = false
    el('status').textContent = 'Перша сторінка, до 20 тем на запит. Перевірте всі рядки.'
  } catch {
    el('status').textContent = 'Відкрийте Толоку, перевірте з’єднання та вхід і повторіть пошук.'
  } finally { el('run').disabled = false }
}
el('send').onclick = async () => {
  el('send').disabled = el('run').disabled = true
  try {
    const response = await fetch('https://toloka-mcp.onrender.com/results',{
      method:'POST',headers:{'Content-Type':'application/json'},body:payload,
      credentials:'omit',redirect:'error',signal:AbortSignal.timeout(90000)})
    if (!response.ok) throw Error()
    const {code} = await response.json()
    if (!/^[0-9a-f]{32}$/.test(code)) throw Error()
    el('review').hidden = true
    el('done').hidden = false
    el('code').value = code
    el('code').select()
    el('status').textContent = 'Код діє 3 хвилини.'
  } catch { el('status').textContent = 'Не вдалося передати дані. Скоротіть запит або спробуйте пізніше.' }
  finally { el('send').disabled = el('run').disabled = false }
}
