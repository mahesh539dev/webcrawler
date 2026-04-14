import re
from typing import List, Set, Tuple
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup


def parse_page(
    html: str, base_url: str
) -> Tuple[str, str, List[str], str, Set[str]]:
    """
    Returns (title, description, headings, body_text, links).
    links contains only same-domain absolute URLs, fragments stripped.
    """
    soup = BeautifulSoup(html, "html.parser")

    # Title
    title = soup.title.get_text(strip=True) if soup.title else ""

    # Meta description
    description = ""
    meta = soup.find("meta", attrs={"name": "description"})
    if meta:
        description = meta.get("content", "")

    # Headings h1–h3
    headings: List[str] = []
    for tag in soup.find_all(["h1", "h2", "h3"]):
        text = tag.get_text(strip=True)
        if text:
            headings.append(text)

    # Body text — remove noise tags first
    for tag in soup(["script", "style", "nav", "footer", "header", "noscript"]):
        tag.decompose()
    raw_text = soup.get_text(separator=" ", strip=True)
    body_text = re.sub(r"\s+", " ", raw_text).strip()

    # Same-domain links
    base_domain = urlparse(base_url).netloc
    links: Set[str] = set()
    for a in soup.find_all("a", href=True):
        full = urljoin(base_url, a["href"])
        parsed = urlparse(full)
        if parsed.netloc == base_domain and parsed.scheme in ("http", "https"):
            clean = parsed._replace(fragment="").geturl()
            links.add(clean)

    return title, description, headings, body_text, links
