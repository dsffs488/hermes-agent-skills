# windows-fcntl.py 垫片（完整可用版）

> 2026-09-04 hermes-hudui 在 Windows 跑通用。放项目根、命名 `fcntl.py`（import fcntl 才能找到），
> 在 backend/api/*.py 的 `import fcntl` 前插 `sys.path.insert(0, <项目根>)`。

```python
# -*- coding: utf-8 -*-
"""Windows fcntl shim: emulates fcntl.flock via msvcrt.locking."""
import msvcrt
import os

LOCK_EX = 1
LOCK_SH = 2
LOCK_UN = 8
LOCK_NB = 4

_held = {}  # fd -> bool

def flock(fd, operation):
    if operation & LOCK_UN:
        if fd in _held and _held[fd]:
            try:
                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
            except OSError:
                pass
            _held[fd] = False
        return
    if fd in _held and _held[fd]:
        return  # already held by us
    os.lseek(fd, 0, os.SEEK_SET)
    if operation & LOCK_NB:
        try:
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
        except OSError:
            raise BlockingIOError("file lock held by another process")
    else:
        msvcrt.locking(fd, msvcrt.LK_LOCK, 1)
    _held[fd] = True
```

## 修改点（hermes-hudui 实操）

- backend/api/memory.py 与 backend/api/profiles.py：`import fcntl` 前插两行
  `import sys, os` + `sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))`（指向项目根）
- 验证：`python -c "import sys; sys.path.insert(0,'.'); import fcntl; print(fcntl.LOCK_EX)"` 打印 1 即通
- 启动：`cd <hudui根> && source venv/Scripts/activate && hermes-hudui` → http://localhost:3001 返回 200
