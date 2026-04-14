from typing import Dict
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx


_cache: Dict[str, RobotFileParser] = {}


async def get_robots_parser(base_url: str) -> RobotFileParser:
    """Fetch and cache robots.txt for a base URL (scheme://domain)."""
    if base_url in _cache:
        return _cache[base_url]

    robots_url = urljoin(base_url, "/robots.txt")
    parser = RobotFileParser()
    parser.set_url(robots_url)

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(robots_url)
            parser.parse(response.text.splitlines())
    except (httpx.ConnectError, httpx.TimeoutException, httpx.RequestError, OSError):
        # Unreachable robots.txt → mark as checked so can_fetch() allows all
        parser.modified()

    _cache[base_url] = parser
    return parser


def is_allowed(parser: RobotFileParser, url: str) -> bool:
    return parser.can_fetch("*", url)