import os
import streamlit as st
import time
from search_engine import SearchEngine
from ranker import Ranker
from summarizer import Summarizer
from models import SearchReport, SourceType
from llm_client import LLMClient

# ── Streamlit 页面基础配置 ──
st.set_page_config(
    page_title="研究型联网搜索与技术小报工作台",
    page_icon="🔍",
    layout="wide"
)

# ── 初始化 Session State（Streamlit 无状态，跨 rerun 保持数据） ──
def init_session_state():
    if 'report' not in st.session_state:
        st.session_state.report = None          # 当前搜索报告
    if 'searching' not in st.session_state:
        st.session_state.searching = False       # 搜索进行中的标志
    if 'search_history' not in st.session_state:
        st.session_state.search_history = []     # 历史记录列表

# ── 核心搜索流程（被按钮回调调用） ──
def run_search(query, search_top_n, read_top_k, engine="auto"):
    # 参数：query=关键词, search_top_n=搜多少条, read_top_k=分析多少条, engine=搜索引擎
    if not query.strip():
        st.error("请输入搜索关键词")
        return

    st.session_state.searching = True

    # 每次搜索创建新实例（简单但每次重建对象）
    search_engine = SearchEngine()
    ranker = Ranker()
    llm_client = LLMClient()
    summarizer = Summarizer(llm_client=llm_client)

    report = SearchReport(query=query)

    start_time = time.time()
    report.debug_info['start_time'] = start_time

    # ── 阶段1：联网搜索（爬虫方式） ──
    status_placeholder = st.empty()
    status_placeholder.info("🔍 正在进行联网搜索...")

    engine_param = engine if engine != "自动选择" else "auto"
    all_results, engine_used = search_engine.search(query, search_top_n, engine_param)
    # all_results: list[SearchResult] 去重后的原始结果
    # engine_used: 实际用到的搜索引擎名称

    if not all_results:
        st.error("搜索失败：无法获取有效结果")
        st.session_state.searching = False
        return

    status_placeholder.info(f"✅ 搜索完成，获取到 {len(all_results)} 条结果，正在筛选排序...")

    # ── 阶段2：相关性排序 & 过滤 ──
    ranked_results = ranker.rank_results(all_results, query, search_top_n)
    # 按相关性降序排列，过滤掉负面关键词匹配的结果

    report.engine_used = engine_used
    report.results = ranked_results
    report.total_results = len(ranked_results)
    report.search_top_n = search_top_n
    report.read_top_k = read_top_k

    # ── 阶段3：逐条抓取正文（串行，瓶颈所在） ──
    total_to_read = len(ranked_results)
    status_placeholder.info(f"📄 正在读取正文内容，共 {total_to_read} 条...")

    progress_bar = st.progress(0)
    fetch_log = []

    for i, result in enumerate(ranked_results):
        progress_bar.progress((i + 1) / total_to_read)
        fetch_log.append(f"读取 {i+1}/{total_to_read}: {result.title[:30]}...")

        success, content, error = search_engine.fetch_content(result.url)
        # fetch_content 返回 (是否成功, 正文文本, 错误信息)
        result.content = content
        result.content_fetched = success
        if not success:
            result.fetch_error = error
            fetch_log[-1] += f" ❌ ({error[:20]}...)"
        else:
            fetch_log[-1] += f" ✅"

    progress_bar.empty()
    status_placeholder.info("📝 正在生成总结报告...")

    # ── 阶段4：生成摘要报告 ──
    successful_fetches = sum(1 for r in ranked_results if r.content_fetched)
    report.successful_fetches = successful_fetches
    report.fetch_log = fetch_log

    report.final_results = min(successful_fetches, read_top_k)

    top_results = [r for r in ranked_results if r.content_fetched][:read_top_k]
    # 只取成功抓取且排名靠前的 read_top_k 条去生成报告

    summarizer.generate_summary(report, ranked_results, top_results)
    # 优先用 LLM 生成 JSON 格式总结，失败则降级到规则引擎

    # ── 记录耗时与调试信息 ──
    end_time = time.time()
    report.debug_info['end_time'] = end_time
    report.debug_info['total_time'] = end_time - start_time

    ranker_debug = ranker.get_debug_info(ranked_results, query.split())
    report.debug_info.update(ranker_debug)

    status_placeholder.success(f"🎉 搜索完成！成功读取 {successful_fetches}/{total_to_read} 篇文章")

    # ── 保存到历史记录 ──
    history_entry = {
        'query': query,
        'engine': engine_used,
        'time': time.strftime('%Y-%m-%d %H:%M:%S'),
        'results_count': len(ranked_results),
        'successful_fetches': successful_fetches,
        'report': report
    }
    # 避免连续点击重复添加同一条
    if not st.session_state.search_history or st.session_state.search_history[0]['query'] != query:
        st.session_state.search_history.insert(0, history_entry)
        st.session_state.search_history = st.session_state.search_history[:20]  # 最多20条

    st.session_state.report = report
    st.session_state.searching = False


# ===== 页面渲染 =====
init_session_state()

# ── 顶部标题 ──
st.markdown("""
    <div style="text-align: center; padding: 20px 0;">
        <h1 style="font-size: 2.5em; font-weight: bold; color: #1E90FF; margin-bottom: 10px;">
            🔍 研究型联网搜索与技术小报工作台
        </h1>
        <p style="color: #888888; font-size: 1.1em;">
            专业学术检索 · 智能归纳分析 · 技术报告生成
        </p>
    </div>
    """, unsafe_allow_html=True)

# ===== 侧边栏 =====
with st.sidebar:
    # ── 显示 LLM 连接状态 ──
    _llm_client = LLMClient()
    if _llm_client.is_available():
        st.sidebar.success("🤖 大模型总结已就绪")

    # ── 检索配置折叠面板 ──
    with st.expander("⚙️ 检索配置", expanded=True):
        default_query = st.session_state.report.query if st.session_state.report else ""
        sidebar_query = st.text_input("查询关键词", value=default_query, placeholder="请输入搜索关键词", key="sidebar_query")
        sidebar_engine = st.selectbox(
            "搜索引擎",
            ["自动选择", "百度", "搜狗", "Bing", "360搜索"],
            index=0,
            key="sidebar_engine"
        )
        sidebar_search_top_n = st.slider("搜索结果数量", min_value=10, max_value=50, value=20, step=5, key="sidebar_search_top_n")
        sidebar_read_top_k = st.slider("分析报告数量", min_value=3, max_value=20, value=10, step=1, key="sidebar_read_top_k")
        if st.button("🚀 开始检索", use_container_width=True, key="sidebar_search_btn"):
            if sidebar_query.strip():
                run_search(sidebar_query, sidebar_search_top_n, sidebar_read_top_k, sidebar_engine)
            else:
                st.warning("请输入关键词")

    # ── 历史搜索记录折叠面板 ──
    with st.expander("📜 历史搜索记录", expanded=bool(st.session_state.search_history)):
        if st.session_state.search_history:
            for i, entry in enumerate(st.session_state.search_history[:10]):
                col1, col2 = st.columns([3, 1])
                with col1:
                    if st.button(f"🔍 {entry['query']}", key=f"history_{i}", use_container_width=True):
                        saved = entry.get('report')
                        if saved is not None:
                            st.session_state.report = saved
                            st.rerun()
                        else:
                            st.session_state.history_msg = "该历史记录数据已失效，无法恢复"
                with col2:
                    st.caption(f"{entry['time']}")
                st.caption(f"结果: {entry['results_count']}条 | 成功: {entry['successful_fetches']}篇")
        else:
            st.caption("暂无搜索历史")

    if 'history_msg' in st.session_state:
        st.info(st.session_state.history_msg)
        del st.session_state.history_msg

# ===== 主页面：4 个 Tab =====
report = st.session_state.report

tab_summary, tab_overview, tab_list, tab_analysis = st.tabs(["📝 总结小报", "📊 检索状态", "📋 搜索结果", "🔬 分析报告"])

# ── Tab1：总结小报（LLM 生成的结构化报告 + 降级方案） ──
with tab_summary:
    if report and report.summary:
        # 用 "---" 分隔段落，按 Markdown 标题层级渲染
        summary_parts = report.summary.split("---")
        for part in summary_parts:
            part = part.strip()
            if part:
                lines = part.split('\n')
                if lines and lines[0].startswith('##'):
                    title = lines[0][3:].strip()
                    content = '\n'.join(lines[1:]).strip()
                    st.markdown(f"### {title}")
                    if content:
                        st.markdown(content)
                elif lines and lines[0].startswith('###'):
                    title = lines[0][4:].strip()
                    content = '\n'.join(lines[1:]).strip()
                    st.markdown(f"**{title}**")
                    if content:
                        st.markdown(content)
                else:
                    st.markdown(part)

        st.markdown("---")
        st.markdown("""
        > 本页所有结论均基于当前这一次真实联网搜索与正文抽取。若搜索引擎返回验证验证码，系统会回退到可访问的公开结果页，但不会切换到本地模拟数据。
        """)

        # 底部"重新检索"面板（与侧边栏搜索控件重复）
        with st.expander("⚙️ 重新检索", expanded=False):
            col1, col2 = st.columns([3, 1])
            with col1:
                new_query = st.text_input("查询关键词", value=report.query, placeholder="请输入搜索关键词", key="bottom_query")
            with col2:
                new_engine = st.selectbox(
                    "搜索引擎",
                    ["自动选择", "百度", "搜狗", "Bing", "360搜索"],
                    index=0,
                    key="bottom_engine"
                )
            col3, col4 = st.columns(2)
            with col3:
                new_search_top_n = st.slider("搜索结果数量", min_value=10, max_value=50, value=20, step=5, key="bottom_search_top_n")
            with col4:
                new_read_top_k = st.slider("分析报告读取数量", min_value=3, max_value=20, value=10, step=1, key="bottom_read_top_k")
            if st.button("🚀 开始联网检索", use_container_width=True, type="primary", key="bottom_search_btn"):
                if new_query.strip():
                    run_search(new_query, new_search_top_n, new_read_top_k, new_engine)
                else:
                    st.warning("请输入关键词")
    elif report:
        st.warning("暂未生成总结小报（可能是LLM接口异常或搜索结果不足）")
    else:
        # ── 初始空状态：搜索控件（与侧边栏/底部重复） ──
        st.subheader("⚙️ 检索配置")
        col1, col2 = st.columns([3, 1])
        with col1:
            query = st.text_input("查询关键词", value="热泵技术", placeholder="请输入搜索关键词，如：热泵技术、太阳能利用", key="main_query")
        with col2:
            engine = st.selectbox(
                "搜索引擎",
                ["自动选择", "百度", "搜狗", "Bing", "360搜索"],
                index=0,
                key="main_engine"
            )
        col3, col4 = st.columns(2)
        with col3:
            search_top_n = st.slider("搜索结果数量", min_value=10, max_value=50, value=20, step=5, key="main_search_top_n")
        with col4:
            read_top_k = st.slider("分析报告读取数量", min_value=3, max_value=20, value=10, step=1, key="main_read_top_k")
        if st.button("🚀 开始联网检索", use_container_width=True, type="primary", key="main_search_btn"):
            if query.strip():
                run_search(query, search_top_n, read_top_k, engine)
            else:
                st.warning("请输入关键词")
        st.markdown("---")
        # ── 快捷关键词按钮 ──
        st.subheader("🔥 常用检索关键词")
        st.markdown("点击以下关键词可快速开始检索：")
        common_keywords = [
            "热泵技术", "太阳能利用", "地源热泵", "空气源热泵",
            "冰蓄冷", "分布式能源", "暖通空调节能", "建筑节能",
            "余热回收", "变频控制", "热回收通风", "绿色建筑"
        ]
        cols = st.columns(4)
        for i, keyword in enumerate(common_keywords):
            with cols[i % 4]:
                if st.button(f"🔍 {keyword}", use_container_width=True, key=f"ckw_{i}"):
                    run_search(keyword, 20, 10, "自动选择")

# ── Tab2：检索状态概览 ──
with tab_overview:
    if report:
        st.markdown(f"**查询关键词：** {report.query}")
        st.markdown(f"**搜索引擎：** {report.engine_used} ｜ **抓取结果：** {report.total_results} 条 ｜ **正文读取：** {report.successful_fetches} 条 ｜ **搜索数量：** {getattr(report, 'search_top_n', 20)} ｜ **分析数量：** {getattr(report, 'read_top_k', 10)}")

# ── Tab3：搜索结果表格 ──
with tab_list:
    if report:
        st.subheader("📋 所有搜索结果")
        result_table_data = []
        for result in report.results:
            source_type = result.source_type.value
            fetch_status = "✅" if result.content_fetched else "❌"
            result_table_data.append({
                "排名": result.rank,
                "标题": result.title[:60] + "..." if len(result.title) > 60 else result.title,
                "URL": result.url,
                "来源类型": source_type,
                "相关性": f"{result.relevance_score:.1f}",
                "正文读取": fetch_status
            })
        if result_table_data:
            st.dataframe(result_table_data, use_container_width=True, hide_index=True)

        st.markdown("---")
        st.subheader("📖 读取过程")
        if hasattr(report, 'fetch_log') and report.fetch_log:
            with st.expander("查看详细读取日志", expanded=False):
                for log in report.fetch_log:
                    st.write(log)
        else:
            st.write("暂无读取日志")

# ── Tab4：逐条分析报告（纯规则过滤，与 LLM 小报独立） ──
with tab_analysis:
    if report:
        st.subheader("🔬 分析报告")
        analysis_count = 0
        for i, result in enumerate(report.results):
            if not result.content_fetched:
                continue
            # 用硬编码字符串 '技术原理应用发展节能环保' 作为字符级关键词过滤（非常脆弱）
            has_valid_content = False
            if result.content:
                sentences = result.content.split('\n')
                valid_sentences = [s for s in sentences if len(s.strip()) > 30 and any(c in s for c in '技术原理应用发展节能环保')]
                if valid_sentences:
                    has_valid_content = True
            if not has_valid_content:
                continue
            analysis_count += 1
            with st.expander(f"📄 分析报告 {analysis_count}: {result.title[:40]}...", expanded=False):
                st.markdown(f"**来源:** [{result.title}]({result.url})")
                st.markdown(f"**类型:** {result.source_type.value} | **相关性:** {result.relevance_score:.1f}分")
                if result.content:
                    st.markdown("**核心要点:**")
                    sentences = result.content.split('\n')
                    valid_sentences = [s.strip() for s in sentences if len(s.strip()) > 30 and any(c in s for c in '技术原理应用发展节能环保')]
                    # 过滤企业宣传类句子
                    enterprise_keywords = ['品牌', '公司', '企业', '集团', '股份', '有限公司', 'CEO', '董事长', '创始人']
                    filtered_sentences = []
                    for s in valid_sentences:
                        if not any(kw in s for kw in enterprise_keywords):
                            filtered_sentences.append(s)
                    if filtered_sentences:
                        for j, point in enumerate(filtered_sentences[:4], 1):
                            st.markdown(f"{j}. {point[:200]}...")
                    else:
                        st.write("暂无有效技术要点")
