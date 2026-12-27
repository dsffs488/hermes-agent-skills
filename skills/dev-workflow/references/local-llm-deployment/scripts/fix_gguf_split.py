"""修正合并后 GGUF 头的 split.count：2 -> 1（原地 2 字节，值域不变）。

用途：仅排查场景——如果你已经 cat 合并了分片 GGUF 且 Ollama 报
"split GGUF must use llama.cpp split filename pattern"，此脚本可让 header
检查通过。但注意：llama.cpp 分片 tensor 数据跨片交错，cat 后数据错位，
改 header 救不了，模型加载仍会报 missing tensor。正确做法是换单文件源
（如 bartowski 仓库），不要依赖此脚本。

用法：python fix_gguf_split.py <path>
"""
import struct
import sys

path = sys.argv[1] if len(sys.argv) > 1 else r"D:\model\qwen2.5-7b-instruct-q4_k_m.gguf"


def read_string(f):
    n = struct.unpack("<Q", f.read(8))[0]
    return f.read(n).decode("utf-8", "replace")


def skip_value(f, vtype):
    if vtype in (0, 1):
        f.seek(1, 1)
    elif vtype in (2, 3):
        f.seek(2, 1)
    elif vtype in (4, 5, 6):
        f.seek(4, 1)
    elif vtype == 7:
        f.seek(1, 1)
    elif vtype == 8:
        read_string(f)
    elif vtype == 9:
        atype = struct.unpack("<I", f.read(4))[0]
        n = struct.unpack("<Q", f.read(8))[0]
        for _ in range(n):
            skip_value(f, atype)
    elif vtype in (10, 11, 12):
        f.seek(8, 1)
    else:
        raise ValueError(f"vtype {vtype}")


with open(path, "r+b") as f:
    magic = f.read(4)
    assert magic == b"GGUF", f"not GGUF: {magic}"
    struct.unpack("<I", f.read(4))[0]  # version
    struct.unpack("<Q", f.read(8))[0]  # tensor_count
    kv_count = struct.unpack("<Q", f.read(8))[0]
    patched = []
    for i in range(kv_count):
        key = read_string(f)
        vtype = struct.unpack("<I", f.read(4))[0]
        if key == "split.count":
            val = struct.unpack("<H", f.read(2))[0]
            print(f"  [{i}] {key} = {val}")
            f.seek(-2, 1)
            f.write(struct.pack("<H", 1))
            print("      patched -> 1")
            patched.append(key)
        elif key == "split.no":
            val = struct.unpack("<H", f.read(2))[0]
            print(f"  [{i}] {key} = {val} (unchanged)")
        else:
            skip_value(f, vtype)
    print("patched:", patched)
