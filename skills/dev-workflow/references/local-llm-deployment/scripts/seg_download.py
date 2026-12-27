# 多线程分段下载（国内绕过 GitHub/HF 单连接限速）
# 依赖: pip install httpx
# 用法:
#   python seg_download.py test 64 "<url>" "out.bin"        # 测速（每线程 1MB）
#   python seg_download.py full 64 "<url>" "D:\model\x.gguf"  # 完整下载（断点续传）
# 说明:
#   - URL 会跟随 302 重定向（github release / hf-mirror 都是 302）
#   - 中断后重跑同命令会自动续传（段文件按前缀保留）
#   - 输出为绝对路径时，段文件直接写到输出同目录（大文件落目标盘，不占系统盘临时空间）
#   - 实测: GitHub release-assets 64线程 ~1.16MB/s, hf-mirror 64线程 ~3.78MB/s
#   - 多个下载任务并行必须用不同输出文件名（段文件前缀由输出名派生）
#   - 测速虚高（如 8000MB/s）通常是段文件与另一下载任务冲突被跳过，检查输出名
import httpx, os, threading, sys, time

TMP = os.environ.get("TEMP", "/tmp")
SEG_DIR = TMP  # 段文件目录；main() 按输出路径覆盖

def probe(direct):
    with httpx.Client(timeout=15, follow_redirects=True) as c:
        r = c.head(direct)
        total = int(r.headers.get("content-length", 0))
        return total, r.headers.get("accept-ranges", "none")

def dl_segment(direct, i, start, end, results, prefix):
    out = f"{SEG_DIR}/{prefix}_{i}"
    done = os.path.getsize(out) if os.path.exists(out) else 0
    if done >= end - start + 1:
        results[i] = (start, end, True); return
    headers = {"Range": f"bytes={start + done}-{end}"}
    try:
        with httpx.Client(timeout=300, follow_redirects=True) as c:
            with c.stream("GET", direct, headers=headers) as r:
                mode = "ab" if done else "wb"
                with open(out, mode) as f:
                    for chunk in r.iter_bytes(1 << 20):
                        f.write(chunk)
        sz = os.path.getsize(out)
        results[i] = (start, end, sz >= end - start + 1)
    except Exception as e:
        results[i] = (start, end, False, str(e))

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "full"
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 64
    url_override = sys.argv[3] if len(sys.argv) > 3 else None
    out_name = sys.argv[4] if len(sys.argv) > 4 else "out.bin"
    FINAL = out_name if os.path.isabs(out_name) else os.path.join(TMP, out_name)
    global SEG_DIR
    SEG_DIR = os.path.dirname(FINAL) if os.path.isabs(out_name) else TMP
    os.makedirs(SEG_DIR, exist_ok=True)
    prefix = "seg_" + os.path.splitext(os.path.basename(out_name))[0]
    direct = url_override
    total, ar = probe(direct)
    print(f"total={total} accept-ranges={ar}", flush=True)
    if not direct or total == 0 or ar != "bytes":
        print("URL 为空 / 不支持 Range / 探测失败（检查 302 跟随）", flush=True)
        return 1
    if mode == "test":
        test_total = min(total, n * (1 << 20))
        seg = test_total // n
        segs = [(i * seg, (i + 1) * seg - 1 if i < n - 1 else test_total - 1) for i in range(n)]
    else:
        seg = total // n
        segs = [(i * seg, total - 1 if i == n - 1 else (i + 1) * seg - 1) for i in range(n)]
    results = [None] * n
    t0 = time.time()
    threads = [threading.Thread(target=dl_segment, args=(direct, i, s, e, results, prefix)) for i, (s, e) in enumerate(segs)]
    for t in threads: t.start()
    for t in threads: t.join()
    dt = time.time() - t0
    if mode == "test":
        ok = sum(1 for r in results if r and r[2])
        got = sum((r[1] - r[0] + 1) for r in results if r and r[2])
        print(f"TEST: {ok}/{n} ok, {got} bytes in {dt:.1f}s = {got/dt/1024/1024:.2f} MB/s", flush=True)
        for i in range(n):
            p = f"{SEG_DIR}/{prefix}_{i}"
            if os.path.exists(p): os.remove(p)
    else:
        ok = all(r and r[2] for r in results)
        if not ok:
            print("PARTIAL FAIL — rerun same command to resume", flush=True)
            for r in results:
                if r and not r[2]: print("  fail:", r, flush=True)
            return 1
        with open(FINAL, "wb") as out:
            for i in range(n):
                with open(f"{SEG_DIR}/{prefix}_{i}", "rb") as f:
                    out.write(f.read())
        print(f"DONE {FINAL} size={os.path.getsize(FINAL)} in {dt:.1f}s ({total/dt/1024/1024:.2f} MB/s)", flush=True)
        for i in range(n):
            os.remove(f"{SEG_DIR}/{prefix}_{i}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
