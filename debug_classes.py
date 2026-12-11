"""일회성 진단 2: 숨은 go_class_idx 클래스를 열 수 있는지 확인한다."""
import re, requests
from bs4 import BeautifulSoup
from classcard_catalog import make_driver
from batch_learning import login

driver = make_driver()
try:
    login(driver)
    driver.get("https://www.classcard.net/Main")
    import time; time.sleep(3)
    info = driver.execute_script("""
      return [...document.querySelectorAll('input.go_class_idx')].map(el => {
        const p = el.parentElement;
        return {id: el.id, value: el.value, name: el.name,
                parent: p ? (p.tagName + '.' + p.className).slice(0, 80) : '',
                sib: p ? [...p.children].map(c => c.tagName + '.' + (c.className||'') + (c.id ? '#'+c.id : '')).join(' ; ').slice(0, 300) : ''};
      });""")
    for row in info: print("INPUT", row, flush=True)
    src = driver.page_source
    for m in re.finditer(r"go_class_idx", src):
        pass
    js = [m.group(0) for m in re.finditer(r".{0,160}go_class_idx.{0,200}", src) if "<input" not in m.group(0)]
    for snippet in js[:6]: print("JS", re.sub(r"\s+", " ", snippet), flush=True)
    cookies = {c["name"]: c["value"] for c in driver.get_cookies()}
    ua = driver.execute_script("return navigator.userAgent")
    for cid in re.findall(r"go_class_idx_(\d+)", src):
        r = requests.get(f"https://www.classcard.net/ClassMain/{cid}", cookies=cookies, headers={"User-Agent": ua}, timeout=20, allow_redirects=False)
        soup = BeautifulSoup(r.text, "html.parser")
        title = soup.select_one(".cc-class-title, .class-name, .class-title, title")
        alert = re.search(r"alert\(['\"]([^'\"]{0,80})", r.text)
        print(f"CLASS {cid}: status={r.status_code} loc={r.headers.get('Location','')} set-items={len(soup.select('.set-items'))} "
              f"title={(title.get_text(' ', strip=True)[:40] if title else '')!r} alert={alert.group(1) if alert else ''!r}", flush=True)
        if r.status_code == 200:
            cands = [clean for el in soup.select('[class*=class-name],[class*=class-title],[class*=cname],h1,h2,h3')[:6]
                     if (clean := el.get_text(' ', strip=True)[:40])]
            print("   heads:", cands, flush=True)
finally:
    driver.quit()
