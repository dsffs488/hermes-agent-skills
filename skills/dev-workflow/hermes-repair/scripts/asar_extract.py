# LONGTERM: Electron asar 读取器，看 Electron 应用源码时用
"""Minimal Electron .asar reader: list or extract entries by substring filter."""
import json
import os
import struct
import sys


def read_header(f):
    f.seek(0)
    first = f.read(8)
    if len(first) < 8:
        raise SystemExit("not an asar archive")
    header_size = struct.unpack("<I", first[4:8])[0]
    payload = f.read(header_size)
    # pickle payload = [uint32 payload_size][uint32 json_length][json...]
    json_size = struct.unpack("<I", payload[4:8])[0]
    header = json.loads(payload[8:8 + json_size].decode("utf-8"))
    return header, 8 + header_size


def walk(node, prefix=""):
    for name, value in node.get("files", {}).items():
        rel = f"{prefix}/{name}" if prefix else name
        if "files" in value:
            yield from walk(value, rel)
        else:
            yield rel, value


def main(argv):
    archive = argv[1]
    if argv[2] == "--extract":
        pattern, out_dir = argv[3], argv[4]
        extract = True
    else:
        pattern, out_dir, extract = argv[2], None, False

    with open(archive, "rb") as f:
        header, base = read_header(f)
        entries = [(rel, v) for rel, v in walk(header) if pattern in rel]
        if not extract:
            for rel, v in entries:
                print(f"{rel}  {v.get('size')}")
            print(f"### {len(entries)} matched / {sum(1 for _ in walk(header))} total")
            return
        count = 0
        for rel, v in entries:
            if v.get("unpacked"):
                continue
            target = os.path.join(out_dir, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            f.seek(base + int(v["offset"]))
            data = f.read(int(v["size"]))
            with open(target, "wb") as out:
                out.write(data)
            count += 1
        print(f"### extracted {count} files to {out_dir}")


if __name__ == "__main__":
    main(sys.argv)
