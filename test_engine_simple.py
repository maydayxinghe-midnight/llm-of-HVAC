import sys
try:
    reload(sys)
    sys.setdefaultencoding('utf-8')
except:
    pass

from search_engine import SearchEngine

engine = SearchEngine()

print("测试百度搜索 热泵...")
results, engine_name = engine.search("热泵", 10)
print("结果数量:", len(results))
print("使用引擎:", engine_name)

if results:
    for i, r in enumerate(results[:3]):
        print("\n", i+1, ".", r.title[:50])
        print("   URL:", r.url[:60])
        print("   Domain:", r.domain)

print("\n" + "="*50)
print("测试太阳能搜索...")
results2, engine_name2 = engine.search("太阳能", 10)
print("结果数量:", len(results2))
print("使用引擎:", engine_name2)

if results2:
    for i, r in enumerate(results2[:3]):
        print("\n", i+1, ".", r.title[:50])
        print("   URL:", r.url[:60])
        print("   Domain:", r.domain)
