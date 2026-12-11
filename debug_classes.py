"""일회성 진단: /Main 화면에서 클래스 링크가 어떻게 생겼는지 구조만 출력한다."""
import re, time
from selenium.webdriver.common.by import By
from classcard_catalog import make_driver, read_class_links
from batch_learning import login

SCRIPT = r"""
const out = [];
const short = (s) => (s || '').replace(/\s+/g, ' ').trim().slice(0, 40);
for (const el of document.querySelectorAll('*')) {
  const attrs = [...el.attributes].filter(a => /href|onclick|data-|^id$|^class$/.test(a.name))
    .map(a => `${a.name}=${a.value.slice(0, 120)}`);
  const joined = attrs.join(' ');
  if (/class(main|_idx|idx|-idx|_id)|ClassMain|folder|more|더보기|폴더/i.test(joined) || /더보기|폴더|대기|승인/.test(el.childElementCount === 0 ? el.textContent : '')) {
    const vis = el.offsetParent !== null || getComputedStyle(el).position === 'fixed';
    out.push(`${el.tagName.toLowerCase()} vis=${vis} ${joined} | ${el.childElementCount === 0 || el.tagName === 'A' ? short(el.textContent) : ''}`);
  }
}
return out;
"""

driver = make_driver()
try:
    login(driver)
    driver.get("https://www.classcard.net/Main")
    for t in (0, 2, 5, 10):
        time.sleep(t and (t - (0 if t == 2 else (2 if t == 5 else 5))))
        links = read_class_links(driver)
        print(f"[{t}s] read_class_links -> {len(links)}: {[(c['class_id'], c['class_name'][:30]) for c in links]}", flush=True)
    src = driver.page_source
    print("page_source ClassMain ids:", sorted(set(re.findall(r"ClassMain/(\d+)", src, re.I))), flush=True)
    print("other class-id-like:", sorted(set(re.findall(r"class_idx['\"]?\s*[:=]\s*['\"]?(\d+)", src, re.I)))[:50], flush=True)
    print("url:", driver.current_url, flush=True)
    for line in driver.execute_script(SCRIPT)[:250]:
        print("  ", line, flush=True)
finally:
    driver.quit()
