import sys
import io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

from search_engine import SearchEngine

engine = SearchEngine()

print("测试百度搜索...")
results, engine_name = engine.search("热泵", 10)
print(f"结果数量: {len(results)}")
print(f"使用引擎: {engine_name}")

if results:
    for i, r in enumerate(results[:5]):
        title = r.title.replace('\xa0', ' ')
        snippet = r.snippet.replace('\xa0', ' ')[:100] if r.snippet else "无"
        print(f"\n{i+1}. {title}")
        print(f"   URL: {r.url[:80]}...")
        print(f"   Domain: {r.domain}")
        print(f"   Snippet: {snippet}")
        print(f"   Source: {r.source_type.value}")
else:
    print("没有找到结果")

print("\n" + "="*50)
print("测试太阳能搜索...")
results2, engine_name2 = engine.search("太阳能", 10)
print(f"结果数量: {len(results2)}")
print(f"使用引擎: {engine_name2}")

if results2:
    for i, r in enumerate(results2[:5]):
        title = r.title.replace('\xa0', ' ')
        snippet = r.snippet.replace('\xa0', ' ')[:100] if r.snippet else "无"
        print(f"\n{i+1}. {title}")
        print(f"   URL: {r.url[:80]}...")
        print(f"   Domain: {r.domain}")
        print(f"   Snippet: {snippet}")
        print(f"   Source: {r.source_type.value}")
else:
    print("没有找到结果")
