"""本机开发启动脚本，强制 SelectorEventLoop 兼容 psycopg async。

uvicorn CLI 的 --loop asyncio 在 Windows 仍会拿到 ProactorEventLoop
（Python 3.8+ 默认），psycopg 直接报 InterfaceError。绕开 uvicorn CLI，
直接用 asyncio.run + loop_factory 显式控制。

用法：
    uv run python run_dev.py
    uv run python run_dev.py --port 8001  （等价 uvicorn --port 参数）

生产部署用标准 uvicorn 启动，不需要这个脚本（Linux 默认就是
SelectorEventLoop 兼容的 epoll）。
"""

import argparse
import asyncio
import selectors
import sys

import uvicorn


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--reload", action="store_true", help="开启自动重载")
    args = parser.parse_args()

    config = uvicorn.Config(
        "app.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        loop="asyncio",
    )
    server = uvicorn.Server(config)

    if sys.platform == "win32":
        asyncio.run(
            server.serve(),
            loop_factory=lambda: asyncio.SelectorEventLoop(selectors.SelectSelector()),
        )  # type: ignore[call-arg]
    else:
        asyncio.run(server.serve())


if __name__ == "__main__":
    main()
