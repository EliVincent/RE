import hashlib
from pathlib import Path
import time

# 方法1：一行版（标准）
folder_hash = lambda folder: hashlib.md5(
    b"".join(
        str(f.relative_to(folder)).encode() + f.read_bytes()
        for f in sorted(Path(folder).rglob("*"))
        if f.is_file()
    )
).hexdigest()

# 方法2：一行版（超简单 - 只看内容）
folder_hash_simple = lambda folder: hashlib.md5(
    b"".join(f.read_bytes() for f in sorted(Path(folder).rglob("*")) if f.is_file())
).hexdigest()


def folder_hash_names_ultra_fast(folder: str) -> str:
    """
    超极速版：一次性计算
    """
    paths = [
        str(p.relative_to(folder))
        for p in sorted(Path(folder).rglob("*"))
        if p.is_file()
    ]
    return hashlib.sha256("|".join(paths).encode()).hexdigest()


old_hash = new_hash = folder_hash("TEST")
count = 0
print(f"{count}: {new_hash}")
while True:
    time.sleep(0.02)
    # start_time = time.time()
    new_hash = folder_hash("TEST")
    # end_time = time.time()
    # print(f"计算耗时: {end_time - start_time:.6f}s")
    if new_hash != old_hash:
        count += 1
        print(f"{count}: {new_hash}")
        old_hash = new_hash
