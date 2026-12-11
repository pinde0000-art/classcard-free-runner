"""Small browser snapshots for the learning handlers.

Keep input and grading in the existing site flow. Read related DOM values in
one WebDriver command, and poll readiness without reducing failure timeouts.
"""

import time

from selenium.common.exceptions import StaleElementReferenceException
from selenium.webdriver.support.ui import WebDriverWait


class LearningWait(WebDriverWait):
    def __init__(self, driver, timeout, poll_frequency=0.1, ignored_exceptions=None):
        super().__init__(driver, timeout, poll_frequency, ignored_exceptions)


VISIBLE_JS = """
const visible = el => {
  if (!el || !el.isConnected) return false;
  const rect = el.getBoundingClientRect();
  if (!rect.width || !rect.height) return false;
  if (el.checkVisibility) {
    return el.checkVisibility({checkOpacity: true, checkVisibilityCSS: true});
  }
  for (let node = el; node && node.nodeType === 1; node = node.parentElement) {
    const style = getComputedStyle(node);
    if (style.display === 'none' || style.visibility === 'hidden'
        || style.visibility === 'collapse' || Number(style.opacity) === 0) return false;
  }
  return true;
};
const enabled = el => !el.matches(':disabled');
"""


FIRST_VISIBLE_JS = VISIBLE_JS + """
for (const [by, selector] of arguments[0]) {
  let elements;
  if (by === 'css selector') elements = document.querySelectorAll(selector);
  else if (by === 'id') elements = [document.getElementById(selector)];
  else if (by === 'xpath') {
    const result = document.evaluate(selector, document, null,
      XPathResult.ORDERED_NODE_SNAPSHOT_TYPE, null);
    elements = Array.from({length: result.snapshotLength}, (_, i) => result.snapshotItem(i));
  } else throw new Error('Unsupported locator: ' + by);
  for (const el of elements) if (visible(el) && enabled(el)) return el;
}
return null;
"""


def first_visible(driver, selectors):
    return driver.execute_script(FIRST_VISIBLE_JS, selectors)


def first_css(driver, selectors):
    return first_visible(driver, [("css selector", selector) for selector in selectors])


def click_first_available(driver, selectors, timeout=12, native=False):
    """All alternatives share one deadline; a missing first locator never stalls the rest."""
    def click_ready(d):
        element = first_visible(d, selectors)
        if element is None:
            return False
        try:
            if native:
                d.execute_script("arguments[0].scrollIntoView({block:'center'});", element)
                try:
                    element.click()
                except StaleElementReferenceException:
                    return False
                except Exception:
                    d.execute_script("arguments[0].click();", element)
                return element
            d.execute_script(
                "arguments[0].scrollIntoView({block:'center'}); arguments[0].click();",
                element,
            )
            return element
        except StaleElementReferenceException:
            return False  # The site replaced the button between snapshot and click.

    return LearningWait(driver, timeout).until(click_ready)


def visible_text_groups(driver, selectors):
    return driver.execute_script(VISIBLE_JS + """
        return arguments[0].map(selector => [...document.querySelectorAll(selector)]
            .filter(visible).map(el => el.innerText.trim()));
    """, selectors)


def counter_progress(driver):
    values = driver.execute_script(VISIBLE_JS + """
      const first = selector => [...document.querySelectorAll(selector)].find(visible);
      const known = first('.known_count'), total = first('.total_count');
      return known && total ? [known.innerText.trim(), total.innerText.trim()] : null;
    """)
    if values is None:
        return None
    try:
        return int(values[0]), int(values[1])
    except (TypeError, ValueError):
        return None


# 이미 100%를 채운 세트를 다시 열면 "100% Clear!! … 200% 도전 SPACE" 완료 화면이
# 먼저 뜬다. 이 화면의 "N% 도전"을 눌러야 다음 회차 문제가 시작된다.
CHALLENGE_JS = r"""
const visible = (el) => {
  const s = getComputedStyle(el), r = el.getBoundingClientRect();
  return s.display !== 'none' && s.visibility !== 'hidden' && r.width > 0 && r.height > 0;
};
const pattern = /\d+\s*%\s*도전/;
let best = null;
for (const el of document.querySelectorAll('body *')) {
  const text = (el.innerText || '').replace(/\s+/g, ' ').trim();
  if (!pattern.test(text) || text.length > 40 || !visible(el)) continue;
  if (!best || best.contains(el)) best = el;  // 가장 안쪽 요소
}
if (!best) return '';
const target = best.closest('a, button, [onclick], [role=button], [class*=btn]') || best;
target.scrollIntoView({block: 'center'});
target.click();
return (best.innerText || '').replace(/\s+/g, ' ').trim();
"""


def challenge_visible(driver):
    """완료 화면에 다음 회차 "N% 도전" 버튼이 보이는지."""
    return bool(driver.execute_script(
        "return [...document.querySelectorAll('body *')].some((el) => {"
        " const t = (el.innerText || '').replace(/\\s+/g, ' ').trim();"
        " if (!/\\d+\\s*%\\s*도전/.test(t) || t.length > 40) return false;"
        " const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; });"
    ))


def click_challenge(driver):
    """"N% 도전"을 눌러 다음 회차를 시작한다. 눌렀으면 True."""
    from selenium.webdriver.common.action_chains import ActionChains
    from selenium.webdriver.common.keys import Keys

    label = driver.execute_script(CHALLENGE_JS)
    if not label:
        return False
    print(f"완료 화면에서 '{label}'을 눌러 다음 회차를 시작합니다.", flush=True)
    time.sleep(0.6)
    # 클릭이 먹지 않는 화면도 있어 안내대로 SPACE 도 한 번 보낸다.
    if challenge_visible(driver):
        try:
            ActionChains(driver).send_keys(Keys.SPACE).perform()
        except Exception:
            pass
        time.sleep(0.6)
    return True
