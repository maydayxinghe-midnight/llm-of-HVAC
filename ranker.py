import re
from models import SearchResult, SourceType


class Ranker:
    def __init__(self):
        self.source_weights = {
            SourceType.POPULAR_SCIENCE: 35,
            SourceType.GOVERNMENT: 28,
            SourceType.UNIVERSITY: 25,
            SourceType.RESEARCH: 22,
            SourceType.INDUSTRY_ASSOC: 18,
            SourceType.NEWS: 12,
            SourceType.OTHER: 8,
            SourceType.ENTERPRISE: 3
        }

        self.title_keywords = [
            '热泵', '空气源热泵', '水源热泵', '地源热泵', '太阳能',
            '节能', '暖通', '空调', '供暖', '热水', '系统', '技术',
            '原理', '介绍', '什么是', '百科', '科普', '定义', '概念'
        ]

        self.negative_keywords = [
            '股价', '股票', '上市', '市值', '财报', '业绩', '亏损',
            '招聘', '官网', '会员', '登录', '注册', 'app', '下载',
            '价格', '多少钱', '报价', '优惠', '促销', '打折', '购买',
            '采购', '招标', '招商', '代理', '加盟', '招商', '招聘',
            '广告', '推广', '营销', '销售', '抢购', '秒杀', '限量',
            '限时', '特价', '优惠', '满减', '折扣', '免费', '赠送',
            '主管', '主办', '主编', '出版', '杂志社', '学报', '期刊',
            '编辑部', '投稿', '发表', '论文', '摘要', '参考文献', '引用',
            'EI', 'Scopus', 'CSCD', '核心期刊', '主办单位', '主管单位'
        ]

    def rank_results(self, results: list, query: str, top_n: int = 30) -> list:
        if not results:
            return []

        query_terms = [t.strip().lower() for t in query.split() if len(t.strip()) > 1]

        valid_results = []
        for result in results:
            if not self._should_filter(result):
                valid_results.append(result)

        for result in valid_results:
            score = self.calculate_score(result, query_terms)
            result.relevance_score = score

        valid_results.sort(key=lambda x: x.relevance_score, reverse=True)

        for i, result in enumerate(valid_results, 1):
            result.rank = i

        return valid_results[:top_n]

    def _should_filter(self, result: SearchResult) -> bool:
        title_lower = result.title.lower()
        snippet_lower = result.snippet.lower()

        for keyword in self.negative_keywords:
            if keyword in title_lower or keyword in snippet_lower:
                return True

        enterprise_intro_keywords = [
            '品牌焕新', '构建生态', '赋能', '全球战略', '企业介绍',
            '公司简介', '关于我们', '企业文化', '发展历程', '核心团队',
            '企业新闻', '动态', '资讯', '媒体报道', '战略合作',
            '董事长', 'CEO', '总裁', '总经理', '创始人',
            '品牌', '集团', '股份', '有限公司', '科技公司'
        ]
        for keyword in enterprise_intro_keywords:
            if keyword.lower() in title_lower or keyword.lower() in snippet_lower:
                return True

        if result.source_type == SourceType.ENTERPRISE:
            has_tech_keyword = any(keyword in title_lower for keyword in self.title_keywords)
            if not has_tech_keyword:
                return True

        return False

    def calculate_score(self, result: SearchResult, query_terms: list) -> float:
        score = 0.0

        title_lower = result.title.lower()
        snippet_lower = result.snippet.lower()

        for term in query_terms:
            if term in title_lower:
                score += 30
            if term in snippet_lower:
                score += 10

        source_weight = self.source_weights.get(result.source_type, 5)
        score += source_weight

        title_words_found = 0
        for keyword in self.title_keywords:
            if keyword in title_lower:
                title_words_found += 1
        score += title_words_found * 5

        if result.source_type == SourceType.POPULAR_SCIENCE:
            for keyword in self.title_keywords[:10]:
                if keyword in title_lower:
                    score += 15
                    break

        if result.domain:
            domain_lower = result.domain.lower()
            if 'baike' in domain_lower or 'kepu' in domain_lower or 'wikipedia' in domain_lower:
                score += 20
            elif 'gov.cn' in domain_lower:
                score += 15
            elif 'edu.cn' in domain_lower or 'ac.cn' in domain_lower:
                score += 12

        return max(0.0, score)

    def get_debug_info(self, results: list, query_terms: list) -> dict:
        info = {
            'query_terms': query_terms,
            'source_distribution': {},
            'avg_score': 0.0,
            'score_range': {'min': 0, 'max': 0}
        }

        if results:
            scores = [r.relevance_score for r in results]
            info['avg_score'] = sum(scores) / len(scores)
            info['score_range']['min'] = min(scores)
            info['score_range']['max'] = max(scores)

        for source_type in SourceType:
            count = len([r for r in results if r.source_type == source_type])
            if count > 0:
                info['source_distribution'][source_type.value] = count

        return info
