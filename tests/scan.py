from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/chromium')
    page=browser.new_page()
    page.route('**/*',lambda route:route.fulfill(content_type='text/html',body='<html></html>'))
    page.goto('https://toloka.to/')
    page.add_script_tag(content=Path('extension/scan.js').read_text())
    def run(html):
        page.evaluate('html=>{window.fetch=async()=>new Response(html)}',html)
        return page.evaluate("scan(['Test'])")
    sign='<a href="/login.php?logout=true">Вихід</a>'
    assert 'error' in run('Guest')
    assert 'error' in run(sign+'Unexpected')
    assert not run(sign+'За пошуком нічого не знайдено')['pages'][0]['topics']
    r=run(sign+'Пошук дав 76 результати(ів)<table><tr><td><a class="genmed" href="/t123">Test <b>2022</b></a><a class="genmed" href="https://example.com/t1">Bad</a></td></tr></table>')
    print(r)
    assert r['pages'][0]['topics']==[dict(id='123',title='Test 2022')] and r['pages'][0]['limited']
    for href in ['t685794', '/t685794', 'https://toloka.to/t685794#post']:
        html = sign + f'''Пошук дав 1 результат<table><tr><td class="topictitle genmed">
          <a class="genmed" href="{href}">Чорний лебідь / Black Swan</a>
          <a class="genmed" href="//example.org/t111">External</a>
        </td></tr></table>'''
        result = run(html)['pages'][0]
        assert result['topics'] == [dict(id='685794', title='Чорний лебідь / Black Swan')]
        assert not result['limited']
    browser.close()
