import os
import re
from openai import OpenAI


class LLMClient:
    def __init__(self):
        self.api_key = os.environ.get("LLM_API_KEY") or ""
        self.api_base = os.environ.get("LLM_API_BASE") or "https://api.deepseek.com"
        self.model = os.environ.get("LLM_MODEL") or "deepseek-chat"
        self._client = None

    def is_available(self) -> bool:
        return bool(self.api_key)

    def _get_client(self) -> OpenAI:
        if self._client is None:
            self._client = OpenAI(api_key=self.api_key, base_url=self.api_base)
        return self._client

    def summarize_search_results(self, query: str, results_data: list[dict], max_results: int = 20) -> str:
        if not self.is_available() or not results_data:
            return ""

        system_prompt = """你是一个专业的技术研究助手，负责基于联网搜索结果生成高质量的研究总结报告。

请严格按照以下JSON格式输出，不要包含其他内容：
{
  "topic_intro": "简短的段落介绍该技术主题（3-5句话）",
  "core_findings": [
    {"dimension": "技术原理", "content": "关于技术原理的核心发现"},
    {"dimension": "应用场景", "content": "关于应用场景的核心发现"},
    {"dimension": "研究发现", "content": "关于研究发现的核心发现"},
    {"dimension": "发展现状", "content": "关于发展现状的核心发现"}
  ],
  "current_conclusion": "综合结论（3-5句话）",
  "uncertainties": "存在的不确定点和需要进一步研究的问题（2-4句话）",
  "suggestions": "后续研究建议（2-4句话）",
  "important_sources": [
    {"title": "来源标题", "url": "来源URL"}
  ]
}"""

        context_parts = []
        for i, item in enumerate(results_data[:max_results], 1):
            content = item.get("content", "") or ""
            content = re.sub(r'\s+', ' ', content)[:4000]
            context_parts.append(
                f"[来源{i}]\n标题: {item.get('title', '')}\nURL: {item.get('url', '')}\n摘要: {item.get('snippet', '')}\n正文片段: {content}\n"
            )

        user_prompt = f"""搜索主题：{query}

以下是搜索结果：

{chr(10).join(context_parts)}

请根据以上搜索结果，生成一份结构化的研究总结报告（JSON格式）。"""

        try:
            client = self._get_client()
            response = client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.5,
                max_tokens=8192,
                response_format={"type": "json_object"}
            )
            return response.choices[0].message.content
        except Exception as e:
            print(f"LLM API调用失败: {e}")
            return ""
