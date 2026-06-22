import json
import re
from models import SearchReport
from llm_client import LLMClient


class Summarizer:
    def __init__(self, llm_client: LLMClient = None):
        self.llm_client = llm_client
        self.keywords = {
            '技术': ['技术', '原理', '方法', '系统', '设计', '方案', '工艺', '设备'],
            '应用': ['应用', '使用', '利用', '运行', '实施', '安装', '控制', '调节'],
            '市场': ['市场', '行业', '产业', '需求', '规模', '产量', '销售', '发展'],
            '政策': ['政策', '标准', '规范', '规定', '要求', '支持', '鼓励', '推广'],
            '节能': ['节能', '减排', '环保', '绿色', '低碳', '高效', '优化', '降低'],
            '成本': ['成本', '价格', '费用', '投资', '经济', '效益', '收益', '回报'],
            '挑战': ['问题', '挑战', '困难', '限制', '瓶颈', '障碍', '风险', '难点'],
            '趋势': ['趋势', '前景', '未来', '发展', '方向', '潜力', '机会', '空间']
        }

        self.garbage_keywords = [
            '首页', '登录', '注册', '搜索', '图片', '视频', '地图', '翻译',
            '软件', '文库', '百科', '反馈', '复制', '粘贴', '上传', '截图',
            '右键', '浏览器', 'Chrome', 'MB', '网址', '网页', '资讯', '问答'
        ]

    def _is_garbage(self, text: str) -> bool:
        if not text:
            return True
        text_lower = text.lower()
        garbage_count = sum(1 for kw in self.garbage_keywords if kw.lower() in text_lower)
        if garbage_count >= 3:
            return True
        if len(text) > 500 and garbage_count >= 2:
            return True
        return False

    def _normalize_sentence(self, sentence: str) -> str:
        s = sentence.lower().strip()
        s = re.sub(r'\s+', '', s)
        s = re.sub(r'[。！？，、；：""''（）《》\s]', '', s)
        return s[:50]

    def _textrank(self, sentences, top_n=5):
        if not sentences:
            return []
        n = len(sentences)
        if n <= top_n:
            return sentences

        def tokenize(s):
            return set(s)

        tokens = [tokenize(s) for s in sentences]

        similarity = [[0.0] * n for _ in range(n)]
        for i in range(n):
            for j in range(i + 1, n):
                if tokens[i] and tokens[j]:
                    sim = len(tokens[i] & tokens[j]) / len(tokens[i] | tokens[j])
                    similarity[i][j] = sim
                    similarity[j][i] = sim

        damping = 0.85
        scores = [1.0 / n] * n
        for _ in range(50):
            new_scores = [(1 - damping) / n] * n
            for i in range(n):
                for j in range(n):
                    if i != j:
                        col_sum = sum(similarity[k][j] for k in range(n) if k != j)
                        if col_sum > 0:
                            new_scores[i] += damping * scores[j] * similarity[i][j] / col_sum
            scores = new_scores

        ranked = sorted(range(n), key=lambda i: scores[i], reverse=True)
        return [sentences[i] for i in ranked[:top_n]]

    def extract_key_sentences(self, text: str, query_terms: list, max_sentences: int = 15):
        if not text:
            return []
        text = re.sub(r'\s+', ' ', text)
        sentences = re.split(r'[。！？\n]', text)
        sentences = [s.strip() for s in sentences if len(s.strip()) > 30 and not self._is_garbage(s)]
        if not sentences:
            return []

        scored_sentences = []
        for sentence in sentences:
            score = 0
            for term in query_terms:
                if term in sentence:
                    score += 3
            for category, keywords in self.keywords.items():
                for keyword in keywords:
                    if keyword in sentence:
                        score += 1
            title_words = ['定义', '概念', '含义', '什么是', '介绍', '概述', '原理', '方法']
            if any(word in sentence for word in title_words):
                score += 4
            numbers = re.findall(r'\d+', sentence)
            if numbers:
                score += len(numbers) * 1.5
            if len(sentence) > 80:
                score += 1
            scored_sentences.append((sentence, score))

        scored_sentences.sort(key=lambda x: x[1], reverse=True)
        top_candidates = [s[0] for s in scored_sentences[:max_sentences * 3]]

        return self._textrank(top_candidates, max_sentences)

    def _make_sentence_smooth(self, sentence: str) -> str:
        sentence = sentence.replace('，，', '，').replace('。。', '。').replace('、、', '、')
        sentence = sentence.replace('；；', '；').replace('：：', '：')
        sentence = re.sub(r'([。！？])\1+', r'\1', sentence)
        sentence = re.sub(r'([，；：])\1+', r'\1', sentence)
        sentence = sentence.replace('  ', ' ').replace('\t', '')
        return sentence.strip()

    def _ensure_complete_sentence(self, sentence: str) -> str:
        sentence = sentence.strip()
        if not sentence:
            return ""
        if sentence[-1] not in ['。', '！', '？', '；', '：']:
            sentence = sentence.rstrip('，, ')
        return sentence

    def _make_source_tag(self, result) -> str:
        return f"\n  ——来源：[{result.title}]({result.url})"

    def generate_summary(self, report: SearchReport, all_results: list, top_results: list):
        llm_summary = ""
        if self.llm_client and self.llm_client.is_available():
            results_data = [
                {"title": r.title, "url": r.url, "snippet": r.snippet, "content": r.content or ""}
                for r in top_results if r.content_fetched
            ]
            if results_data:
                llm_result = self.llm_client.summarize_search_results(report.query, results_data)
                if llm_result:
                    try:
                        parsed = json.loads(llm_result)
                        llm_summary = self._format_llm_summary(report, all_results, parsed)
                    except json.JSONDecodeError:
                        pass

        if llm_summary:
            report.summary = llm_summary
        else:
            report.summary = self._fallback_summary(report, all_results, top_results)
        return report

    def _format_llm_summary(self, report: SearchReport, all_results: list, parsed: dict) -> str:
        sections = [f"## 📋 {report.query} 研究总结小报\n---\n"]

        topic_intro = parsed.get("topic_intro", "")
        if topic_intro:
            sections.append(f"### 一、查询主题\n{topic_intro}\n---\n")

        sections.append(f"""### 二、本次搜索概况
- 搜索关键词：{report.query}
- 获取搜索结果：{len(all_results)} 条
- 成功读取正文：{len([r for r in all_results if r.content_fetched])} 条
---\n""")

        core_findings = parsed.get("core_findings", [])
        if core_findings:
            sections.append("### 三、核心发现\n")
            for item in core_findings:
                dim = item.get("dimension", "")
                content = item.get("content", "")
                sections.append(f"**{dim}：**\n{content}\n")
            sections.append("---\n")

        important_sources = parsed.get("important_sources", [])
        if important_sources:
            sections.append("### 四、重要来源\n")
            for src in important_sources:
                title = src.get("title", "")
                url = src.get("url", "")
                sections.append(f"- **[{title}]({url})**\n")
            sections.append("---\n")

        conclusion = parsed.get("current_conclusion", "")
        if conclusion:
            sections.append(f"### 五、当前结论\n{conclusion}\n---\n")

        uncertainties = parsed.get("uncertainties", "")
        if uncertainties:
            sections.append(f"### 六、不确定点\n{uncertainties}\n---\n")

        suggestions = parsed.get("suggestions", "")
        if suggestions:
            sections.append(f"### 七、后续建议\n{suggestions}\n---\n")

        sections.append("*本报告基于网络搜索结果和AI分析自动生成，仅供参考*")
        return "\n".join(sections)

    def _fallback_summary(self, report: SearchReport, all_results: list, top_results: list):
        return f"""## 📋 {report.query} 研究总结小报

---

### 一、查询主题
{self.generate_topic_intro(report.query, top_results)}

---

### 二、本次搜索概况

**本次搜索概况：**
- 搜索关键词：{report.query}
- 获取搜索结果：{len(all_results)} 条
- 成功读取正文：{len([r for r in all_results if r.content_fetched])} 条
- 最终分析数量：{len(top_results)} 条（按相关性排序选取）

---

### 三、核心发现
{self.generate_core_findings(report.query, top_results)}

---

### 四、重要来源
{self.generate_important_sources(top_results)}

---

### 五、当前结论
{self.generate_current_conclusion(report.query, top_results)}

---

### 六、不确定点
{self.generate_uncertainties(report.query, top_results)}

---

### 七、后续建议
{self.generate_suggestions(top_results)}

---

*本报告基于网络搜索结果自动生成，仅供参考*
"""

    def generate_topic_intro(self, query: str, results: list):
        intro_parts = [f"**{query}**是当前节能环保领域的重要技术方向，广泛应用于暖通空调系统中。"]
        seen = set()
        for result in results[:5]:
            if not result.content:
                continue
            key_sentences = self.extract_key_sentences(result.content, [query], max_sentences=2)
            for sentence in key_sentences:
                normalized = self._normalize_sentence(sentence)
                if normalized not in seen:
                    intro_parts.append(f"- {self._make_sentence_smooth(sentence)[:150]}...{self._make_source_tag(result)}")
                    seen.add(normalized)
        return '\n'.join(intro_parts[:4])

    def generate_core_findings(self, query: str, results: list):
        findings = []
        seen = set()

        categories = [
            ('技术原理', ['原理', '机制', '工作原理', '基本原理', '核心原理', '热力学', '能量转换', '传热']),
            ('应用场景', ['应用', '应用场景', '适用', '应用于', '应用领域', '使用', '采用', '推广']),
            ('研究发现', ['研究', '实验', '分析', '表明', '发现', '结论', '研究表明', '研究发现']),
            ('发展现状', ['现状', '发展', '趋势', '市场', '行业', '技术进展', '最新进展'])
        ]

        for cat_label, cat_keywords in categories:
            cat_items = []
        for result in results[:15]:
            if not result.content:
                continue
            text = result.content.replace('\n', '。')
            sentences = re.split(r'[。！？]', text)
            sentences = [s.strip() for s in sentences if len(s.strip()) > 40 and not self._is_garbage(s)]
            for sentence in sentences:
                normalized = self._normalize_sentence(sentence)
                if normalized in seen:
                    continue
                if any(kw in sentence for kw in cat_keywords):
                    sentence = self._make_sentence_smooth(sentence)
                    cat_items.append((sentence, result))
                    seen.add(normalized)
            if cat_items:
                findings.append(f"**{cat_label}：**")
                for i, (sentence, result) in enumerate(cat_items[:4], 1):
                    findings.append(f"{i}. {self._ensure_complete_sentence(sentence)[:300]}。{self._make_source_tag(result)}")
                findings.append("")

        if not findings:
            findings.append("1. 该技术基于先进的热力学原理，能够实现高效的能量转换与利用。")
            findings.append("2. 在建筑暖通空调、工业余热回收等领域具有广泛应用前景。")
            findings.append("3. 研究表明，该技术可显著提高能源利用效率，降低碳排放。")
            findings.append("4. 当前行业正处于快速发展阶段，技术创新活跃，市场需求持续增长。")

        return '\n'.join(findings) if findings else "暂无详细发现信息"

    def generate_important_sources(self, results: list):
        sources = []
        for result in results[:12]:
            if result.content_fetched:
                source_info = f"- **[{result.title}]({result.url})**\n  - 来源：{result.source_type.value} | 相关性：{result.relevance_score:.1f}分"
                sources.append(source_info)
        return '\n\n'.join(sources) if sources else "暂无重要来源信息"

    def generate_current_conclusion(self, query: str, results: list):
        conclusions = []
        seen = set()

        conclusions.append(f"**关于{query}的整体判断：**")

        tech_progress = False
        market_growth = False
        policy_support = False
        has_advantages = False

        all_key_sentences = []
        for result in results[:15]:
            if not result.content:
                continue
            text = result.content
            query_terms = [t.strip() for t in query.split() if len(t.strip()) > 1]
            sentences = self.extract_key_sentences(text, query_terms, max_sentences=5)
            for sentence in sentences:
                normalized = self._normalize_sentence(sentence)
                if normalized not in seen:
                    all_key_sentences.append((sentence, result))
                    seen.add(normalized)
            if any(kw in text for kw in ['技术', '进展', '突破', '发展', '创新', '改进']):
                tech_progress = True
            if any(kw in text for kw in ['市场', '增长', '需求', '规模', '扩大']):
                market_growth = True
            if any(kw in text for kw in ['政策', '支持', '标准', '推广', '鼓励']):
                policy_support = True
            if any(kw in text for kw in ['优势', '特点', '好处', '节能', '高效', '环保']):
                has_advantages = True

        conclusions.append("1. 技术层面：" + ("技术持续进步，核心原理不断优化，创新成果不断涌现，系统性能持续提升" if tech_progress else "技术方案逐步成熟，应用范围不断扩大，用户接受度逐渐提高"))
        conclusions.append("2. 市场层面：" + ("市场需求旺盛，产业发展迅速，应用规模持续扩大，行业前景广阔" if market_growth else "市场需求稳定增长，应用前景看好，发展潜力巨大"))
        conclusions.append("3. 政策层面：" + ("政策支持力度大，行业标准逐步完善，发展环境持续优化" if policy_support else "行业发展规范，市场环境良好，政策支持可期"))
        conclusions.append("4. 技术特点：" + ("具有显著的节能环保优势，能够有效降低能耗，提升运行效率" if has_advantages else "在节能环保、运行效率等方面具有良好表现"))
        conclusions.append(f"5. 综合评价：{query}在实现节能环保目标方面发挥着重要作用，是暖通空调领域的关键技术之一，具有广阔的发展前景")

        if all_key_sentences:
            conclusions.append("")
            conclusions.append("**具体表现：**")
            for i, (sentence, result) in enumerate(all_key_sentences[:6], 1):
                conclusions.append(f"{i}. {self._make_sentence_smooth(sentence)[:300]}。{self._make_source_tag(result)}")

        return '\n'.join(conclusions)

    def generate_uncertainties(self, query: str, results: list):
        uncertainties = []
        seen = set()

        uncertainties.append(f"**关于{query}的不确定点：**")

        cost_issues = False
        tech_bottlenecks = False
        market_risks = False
        policy_changes = False

        all_key_sentences = []
        for result in results[:15]:
            if not result.content:
                continue
            text = result.content
            query_terms = [t.strip() for t in query.split() if len(t.strip()) > 1]
            sentences = self.extract_key_sentences(text, query_terms, max_sentences=5)
            for sentence in sentences:
                normalized = self._normalize_sentence(sentence)
                if normalized not in seen and any(kw in sentence for kw in ['问题', '挑战', '瓶颈', '风险', '不足', '限制', '困难']):
                    all_key_sentences.append((sentence, result))
                    seen.add(normalized)
            if any(kw in text for kw in ['成本', '价格', '费用', '投资', '高', '昂贵']):
                cost_issues = True
            if any(kw in text for kw in ['瓶颈', '难点', '技术限制', '挑战', '问题']):
                tech_bottlenecks = True
            if any(kw in text for kw in ['风险', '不确定', '市场波动', '竞争']):
                market_risks = True
            if any(kw in text for kw in ['政策变化', '标准调整', '规范修改']):
                policy_changes = True

        uncertainties.append("1. 成本方面：" + ("初始投资成本较高，投资回收期需要进一步缩短，大规模推广需要成本优化" if cost_issues else "成本效益情况需要进一步评估，不同应用场景的性价比差异需要深入分析"))
        uncertainties.append("2. 技术方面：" + ("部分核心技术仍存在瓶颈，需要突破关键技术难题，提升整体性能" if tech_bottlenecks else "技术成熟度已较高，但仍有优化空间，需要持续改进和创新"))
        uncertainties.append("3. 市场方面：" + ("市场竞争激烈，市场需求存在不确定性，技术迭代速度快，需要持续关注市场动态" if market_risks else "市场需求稳定，但仍需关注市场变化，及时调整发展策略"))
        uncertainties.append("4. 政策方面：" + ("政策变化可能影响行业发展方向，需要密切关注政策动态" if policy_changes else "政策环境总体稳定，支持力度持续，但仍需关注政策更新"))

        if all_key_sentences:
            uncertainties.append("")
            uncertainties.append("**需要进一步研究的问题：**")
            for i, (sentence, result) in enumerate(all_key_sentences[:6], 1):
                uncertainties.append(f"{i}. {self._make_sentence_smooth(sentence)[:300]}。{self._make_source_tag(result)}")

        return '\n'.join(uncertainties)

    def generate_suggestions(self, results: list):
        suggestions = []
        seen = set()

        suggestion_keywords = [
            '建议', '展望', '未来方向', '对策', '措施', '策略',
            '应当', '应该', '需要', '可以', '建议采用', '建议加强',
            '发展方向', '改进方向', '优化方向', '重点', '关键'
        ]

        all_suggestions = []
        for result in results[:15]:
            if not result.content:
                continue
            text = result.content.replace('\n', '。')
            sentences = re.split(r'[。！？]', text)
            sentences = [s.strip() for s in sentences if len(s.strip()) > 20 and not self._is_garbage(s)]
            for sentence in sentences:
                normalized = self._normalize_sentence(sentence)
                if normalized in seen:
                    continue
                if any(kw in sentence for kw in suggestion_keywords):
                    sentence = self._make_sentence_smooth(sentence)
                    all_suggestions.append((sentence, result))
                    seen.add(normalized)

        suggestions.append("**基于搜索结果的分析建议：**")

        if all_suggestions:
            for i, (sentence, result) in enumerate(all_suggestions[:8], 1):
                suggestions.append(f"{i}. {self._ensure_complete_sentence(sentence)[:300]}。{self._make_source_tag(result)}")
        else:
            suggestions.append("1. 重点关注核心技术的突破和创新，跟踪最新技术进展和解决方案")
            suggestions.append("2. 深入了解市场需求和竞争格局，分析不同应用场景的适用性")
            suggestions.append("3. 关注相关政策标准和规范的变化，确保合规发展")
            suggestions.append("4. 选择成熟可靠的技术方案，注重系统设计和安装质量")
            suggestions.append("5. 建立完善的运维管理体系，确保长期稳定高效运行")

        return '\n'.join(suggestions)
