# 国行 Apple 官网实时报价抓取

web_search/web_extract 后端全挂（SSL 失败）时的可靠兜底：直接 curl 官网并解析页内 JSON。

## 步骤
```bash
curl -s --compressed "https://www.apple.com.cn/shop/buy-mac/macbook-pro" -A "Mozilla/5.0" -o mbp.html
```
- `--compressed` 必须加：页面是压缩传输，不加会拿到乱码。
- 不走代理也能通（apple.com.cn 国内直连）；走 Clash 代理也一样返回。

## 解析价格
页面内嵌 JSON 有 `"prices":{...}` 段，key 编码规格：
`{14inch|16inch}-{silver|spaceblack}-{standard|nano_texture}-{m5|m5pro|m5max}-{cpu核}-{gpu核}`

```python
import re
h = open('mbp.html', encoding='utf-8', errors='ignore').read()
m = re.search(r'"prices":\{', h)
seg = h[m.start():m.start()+20000]
pairs = re.findall(r'"([\w\-]+)":\{[^{}]*?(RMB [\d,]+)', seg)
for k, v in pairs:
    print(k, v)
```

注意：key 里不含内存/硬盘，同一芯片核心数的不同内存档价格并列，需结合文字列表（同页 `MacBook Pro, 14-inch, M5 Pro Chip, ... NGB memory, ... storage` 段落）对齐后判断哪档对应哪个价。

## 参考（2026-09 实抓，价格会变，仅作量级校验）
- 14寸 M5 16GB/1TB = ¥15,999 起
- 14寸 M5 Pro 24GB/1TB = ¥19,999；48GB/2TB ≈ ¥23,374+
- 16寸 M5 Pro 24GB/1TB = ¥24,999；48GB ≈ ¥26,124
- M5 Max 36GB = ¥33,999 起（16寸 ¥35,999）；40核GPU/48GB = ¥40,999+
