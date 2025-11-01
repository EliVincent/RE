# test_monitor_performance.py
import os
import time
import random
import threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, wait, ALL_COMPLETED


# 对file_nums个文件进行operations次随机文件操作（创建、修改、删除）
def stress_test(test_dir, file_nums, operations=1000):
    """压力测试：模拟大量文件操作"""
    test_path = Path(test_dir)

    count = 1

    def operation(id, count):
        file_path = test_path / f"test_file_{random.randint(1, file_nums)}.txt"
        op = random.choice(["create", "modify", "delete"])
        match op:
            case "create":
                t = time.time()
                if file_path.exists():
                    return count  # 已存在则跳过
                file_path.touch()  # touch默认不会覆盖已存在文件
                if file_path.exists():
                    print(f"{count}: {op} {file_path} at {t-start_time:.6f}s")
                    count += 1
            case "modify":
                if file_path.exists():
                    with open(file_path, "w") as f:
                        t = time.time()
                        f.write(f"Modified by worker {id} at {time.time()}\n")
                    print(f"{count}: {op} {file_path} at {t-start_time:.6f}s")
                    count += 1
            case "delete":
                if file_path.exists():
                    t = time.time()
                    file_path.unlink()
                    print(f"{count}: {op} {file_path} at {t-start_time:.6f}s")
                    count += 1
        return count

    # 线程池管理线程
    start_time = time.time()

    # with ThreadPoolExecutor(max_workers=10) as pool:
    #     all_tasks = [pool.submit(operation, i) for i in range(operations)]
    #     wait(all_tasks, return_when="ALL_COMPLETED")
    for i in range(operations):
        count = operation(i, count)
        time.sleep(0.05)  # 控制操作间隔，避免过快

    elapsed = time.time() - start_time
    print(f"✅ 压力测试完成: {count-1}个操作, 耗时{elapsed:.6f}秒")
    print(f"   平均速度: {operations/elapsed:.6f} ops/s")


if __name__ == "__main__":
    # 每次运行前清空文件夹
    test_dir = "./TEST"
    # if os.path.exists(test_dir):
    #     for f in os.listdir(test_dir):
    #         fp = os.path.join(test_dir, f)
    #         if os.path.isfile(fp):
    #             os.remove(fp)
    #         else:
    #             os.rmdir(fp)
    # else:
    #     os.makedirs(test_dir)
    stress_test(test_dir, file_nums=10, operations=50)
