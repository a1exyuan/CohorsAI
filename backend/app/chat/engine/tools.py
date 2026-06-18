"""Tavily 联网搜索工具。"""

import httpx

from app.core.config import settings
from app.core.exceptions import UpstreamError

TAVILY_SEARCH_URL = "https://api.tavily.com/search"
TAVILY_TIMEOUT = 8.0


async def tavily_search(query: str, max_results: int = 5) -> list[dict[str, str]]:
    """调用 Tavily Search API，返回 [{title, url, content}, ...]。

    超时或 API key 缺失都抛 UpstreamError，由 SSE error 事件下发。
    """
    if not settings.tavily_api_key:
        raise UpstreamError(service="SEARCH")

    async with httpx.AsyncClient(timeout=TAVILY_TIMEOUT) as client:
        try:
            resp = await client.post(
                TAVILY_SEARCH_URL,
                json={
                    "api_key": settings.tavily_api_key,
                    "query": query,
                    "max_results": max_results,
                },
            )
            resp.raise_for_status()
        except (httpx.TimeoutException, httpx.HTTPStatusError) as e:
            raise UpstreamError(service="SEARCH") from e

    data = resp.json()
    results: list[dict[str, str]] = []
    for item in data.get("results", []):
        results.append(
            {
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "content": item.get("content", ""),
            }
        )
    return results


def format_search_results(results: list[dict[str, str]]) -> str:
    """格式化搜索结果为可注入 system prompt 的文本。"""
    if not results:
        return "没有找到相关结果。"
    lines: list[str] = []
    for i, r in enumerate(results, 1):
        lines.append(f"[{i}] {r['title']}")
        lines.append(f"    {r['url']}")
        # 内容截断到 300 字防 prompt 过长
        content = r["content"][:300] + ("..." if len(r["content"]) > 300 else "")
        lines.append(f"    {content}\n")
    return "\n".join(lines)
