from app.crawler.parser import parse_page

BASE_URL = "https://example.com"


def test_extracts_title():
    html = "<html><head><title>My Page</title></head><body><p>Text</p></body></html>"
    title, _, _, _, _ = parse_page(html, BASE_URL)
    assert title == "My Page"


def test_missing_title_returns_empty_string():
    html = "<html><body><p>Text</p></body></html>"
    title, _, _, _, _ = parse_page(html, BASE_URL)
    assert title == ""


def test_extracts_meta_description():
    html = '<html><head><meta name="description" content="A great page"></head><body>Text</body></html>'
    _, description, _, _, _ = parse_page(html, BASE_URL)
    assert description == "A great page"


def test_missing_description_returns_empty_string():
    html = "<html><body><p>Text</p></body></html>"
    _, description, _, _, _ = parse_page(html, BASE_URL)
    assert description == ""


def test_extracts_headings():
    html = "<html><body><h1>Main</h1><h2>Sub</h2><h3>Sub-sub</h3></body></html>"
    _, _, headings, _, _ = parse_page(html, BASE_URL)
    assert headings == ["Main", "Sub", "Sub-sub"]


def test_body_text_excludes_scripts_and_styles():
    html = "<html><body><script>alert('x')</script><style>.a{}</style><p>Clean text</p></body></html>"
    _, _, _, body_text, _ = parse_page(html, BASE_URL)
    assert "alert" not in body_text
    assert ".a{}" not in body_text
    assert "Clean text" in body_text


def test_extracts_same_domain_links():
    html = """<html><body>
        <a href="/about">About</a>
        <a href="https://example.com/blog">Blog</a>
        <a href="https://other.com/page">External</a>
    </body></html>"""
    _, _, _, _, links = parse_page(html, BASE_URL)
    assert "https://example.com/about" in links
    assert "https://example.com/blog" in links
    assert "https://other.com/page" not in links


def test_link_fragments_are_stripped():
    html = '<html><body><a href="/page#section">Link</a></body></html>'
    _, _, _, _, links = parse_page(html, BASE_URL)
    assert "https://example.com/page" in links
    assert any("#" in l for l in links) is False


def test_duplicate_links_deduplicated():
    html = """<html><body>
        <a href="/page">One</a>
        <a href="/page">Two</a>
    </body></html>"""
    _, _, _, _, links = parse_page(html, BASE_URL)
    page_links = [l for l in links if l == "https://example.com/page"]
    assert len(page_links) == 1
