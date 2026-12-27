"""番茄微头条批量发布：给短故事挂 #故事推荐# 文案。

用法：
    py fq_weitt.py posts.json [--dry]

posts.json: [{"short": "短篇标题", "copy": "#故事推荐#..."}, ...]
  - short 必须与「选择短篇」弹层里的标题完全一致（可传标题前 12 字以上做匹配）
  - copy 以 #故事推荐# 开头，<=200 字，不带链接

前置：Edge 调试实例已开 CDP 9222 且番茄作家后台已登录。
--dry 只填不发，用于核对挂载与字数，不消耗发布机会。
成功判据：列表计数递增 + 出现该条文案前缀（脚本会打印）。
不代输任何账号密码。
"""
import json
import os
import sys

for _k in ('PYTHONPATH', 'PYTHONHOME', 'http_proxy', 'https_proxy', 'HTTP_PROXY', 'HTTPS_PROXY'):
    os.environ.pop(_k, None)
os.environ['NO_PROXY'] = '127.0.0.1,localhost'

from playwright.sync_api import sync_playwright

URL = 'https://fanqienovel.com/main/writer/short-recommend'


def main():
    if len(sys.argv) < 2:
        print('usage: py fq_weitt.py posts.json [--dry]')
        return 2
    posts = json.load(open(sys.argv[1], encoding='utf-8'))
    dry = '--dry' in sys.argv

    with sync_playwright() as p:
        b = p.chromium.connect_over_cdp('http://127.0.0.1:9222')
        ctx = b.contexts[0]
        pg = ctx.new_page()
        try:
            pg.goto(URL, wait_until='domcontentloaded', timeout=45000)
            pg.wait_for_timeout(6000)
            for i, po in enumerate(posts):
                pg.get_by_text('新建微头条').first.click()
                pg.wait_for_timeout(2500)
                ta = pg.locator('textarea').first
                ta.click()
                ta.fill(po['copy'])
                pg.wait_for_timeout(1200)
                pg.get_by_text('选择短篇').first.click()
                pg.wait_for_timeout(2500)
                try:
                    pg.locator('.arco-modal').get_by_text(po['short']).first.click(timeout=8000)
                    pg.wait_for_timeout(800)
                    pg.locator('.arco-modal').get_by_text('确定').first.click(timeout=6000)
                    pg.wait_for_timeout(2000)
                    print(i, 'ATTACHED', po['short'][:18])
                except Exception as e:
                    print(i, 'ATTACH_FAIL', repr(e)[:110])
                body = pg.evaluate('document.body.innerText')
                j = body.find('发布微头条')
                print(i, 'STATE', (body[j:j + 220] if j >= 0 else body[:150]).replace('\n', ' | '))
                if dry:
                    print(i, 'DRY_STOP')
                    break
                try:
                    pg.locator('.arco-drawer').get_by_role('button', name='发布').first.click(timeout=6000)
                except Exception:
                    pg.get_by_role('button', name='发布').first.click(timeout=6000)
                pg.wait_for_timeout(5000)
                print(i, 'AFTER', pg.evaluate('document.body.innerText')[:200].replace('\n', ' | '))
                pg.reload(wait_until='domcontentloaded')
                pg.wait_for_timeout(5000)
        finally:
            pg.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
