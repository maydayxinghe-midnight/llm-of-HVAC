import sys
sys.stdout = open(sys.stdout.fileno(), mode='w', encoding='utf-8', buffering=1)

import time
from search_engine import SearchEngine

print("=== 测试各搜索引擎 ===")
engine = SearchEngine()

search_engines = ["百度", "Bing", "搜狗", "360搜索"]

for eng in search_engines:
    print(f"\n测试 {eng}...")
    start_time = time.time()
    try:
        results, engine_name = engine.search('热泵', 15, eng)
        elapsed = time.time() - start_time
        print(f"   耗时: {elapsed:.2f}秒")
        print(f"   结果数: {len(results)}")
        if results:
            print(f"   前3条:")
            for i, r in enumerate(results[:3], 1):
                print(f"     {i}. [{r.source_type.value}] {r.title[:40]}")
        else:
            print(f"   失败: {engine_name}")
    except Exception as e:
        print(f"   错误: {e}")
