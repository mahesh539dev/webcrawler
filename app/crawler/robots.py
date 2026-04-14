from dataclasses import dataclass
from typing import Dict
from urllib.parse import urljoin
from urllib.robotparser import RobotFileParser

import httpx


@dataclass
class RobotsInfo:
    parser: RobotFileParser
    disallow_all: bool = False  # True when robots.txt was unreachable


_cache: Dict[str, RobotsInfo] = {}


async def get_robots_parser(base_url: str) -> RobotsInfo:
    """Fetch and cache robots.txt for a base URL (scheme://domain)."""
    if base_url in _cache:
        return _cache[base_url]

    robots_url = urljoin(base_url, "/robots.txt")
    parser = RobotFileParser()
    parser.set_url(robots_url)
    info = RobotsInfo(parser=parser)

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(robots_url)
            parser.parse(response.text.splitlines())
    except Exception:
        # Unreachable robots.txt → allow everything
        info.disallow_all = True

    _cache[base_url] = info
    return info


def is_allowed(info: RobotsInfo, url: str) -> bool:
    if info.disallow_all:
        return True
    return info.parser.can_fetch("*", url)
