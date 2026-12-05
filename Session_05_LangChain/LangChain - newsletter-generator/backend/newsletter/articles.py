import asyncio
import ipaddress
from itertools import islice

import aiohttp
from aiohttp.resolver import ThreadedResolver
from bs4 import BeautifulSoup
from yarl import URL

from .models import Article

FETCH_SECONDS = 12
MAX_BYTES = 2_000_000
MAX_TEXT = 16_000
MAX_REDIRECTS = 4
REDIRECT_STATUSES = {301, 302, 303, 307, 308}
IPV6_TRANSLATION = tuple(map(ipaddress.ip_network, ("64:ff9b::/96", "64:ff9b:1::/48", "2002::/16", "2001::/32")))


class ArticleError(ValueError):
    pass


class BlockedDestination(ArticleError):
    pass


def require_public_address(address):
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped is not None:
            return require_public_address(ip.ipv4_mapped)
        if any(ip in network for network in IPV6_TRANSLATION) or ip.is_site_local:
            raise BlockedDestination("Use a URL on the public internet.")
    if not ip.is_global or ip.is_multicast or ip.is_reserved:
        raise BlockedDestination("Use a URL on the public internet.")


class PublicResolver(ThreadedResolver):
    async def resolve(self, host, port=0, family=0):
        records = await super().resolve(host, port, family)
        for record in records:
            require_public_address(record["host"])
        # aiohttp connects directly to these validated addresses and uses the URL hostname for TLS.
        return records


def checked_url(raw):
    try:
        if len(raw) > 2048 or "\\" in raw or any(ord(char) <= 32 or ord(char) == 127 for char in raw):
            raise ValueError
        url = URL(raw)
        host = url.raw_host
        port = url.port
        if url.scheme not in {"http", "https"} or not host or url.raw_user is not None or url.raw_password is not None:
            raise ValueError
        if "%" in host or port is None or not 0 < port <= 65535:
            raise ValueError
    except (ValueError, UnicodeError):
        raise ArticleError("Enter a valid public article URL beginning with https:// or http://.") from None
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        # aiohttp can treat short or integer IPv4 spellings as literals and skip DNS.
        if ":" in host or host.replace(".", "").isdigit():
            raise BlockedDestination("Use a public hostname or an unambiguous public IP address.") from None
        return url.with_fragment(None)
    require_public_address(ip)
    return url.with_fragment(None)


def extract_article(article_id, url, html):
    soup = BeautifulSoup(html, "html.parser")
    for node in soup.select("script, style, nav, footer, aside, form, noscript, [hidden], [aria-hidden=true]"):
        node.decompose()
    article = soup.select_one("article")
    main = soup.select_one("main, [role=main]")
    for container in (article, main, soup.body, soup):
        if container is None:
            continue
        paragraphs = (" ".join(p.stripped_strings) for p in container.select("p") if p.find_parent("header") is None)
        content = "\n\n".join(dict.fromkeys(p for p in paragraphs if len(p) >= 35))
        if len(content) >= 200:
            heading = container.select_one("h1") or soup.select_one("h1, title")
            title = " ".join(heading.stripped_strings)[:180] if heading else ""
            return Article(article_id, str(url), title or f"Article {article_id}", content[:MAX_TEXT])
    raise ArticleError("No usable article text was found. Try a public article with readable HTML paragraphs.")


async def fetch_article(article_id, raw):
    url = checked_url(raw.strip())
    connector = aiohttp.TCPConnector(resolver=PublicResolver(), use_dns_cache=False)
    try:
        async with asyncio.timeout(FETCH_SECONDS), aiohttp.ClientSession(
            connector=connector,
            trust_env=False,
            cookie_jar=aiohttp.DummyCookieJar(),
            auto_decompress=False,
            headers={"User-Agent": "NewsletterTeachingDemo/1.0", "Accept-Encoding": "identity"},
        ) as session:
            for hop in range(MAX_REDIRECTS + 1):
                async with session.get(url, allow_redirects=False) as response:
                    if response.status in REDIRECT_STATUSES:
                        location = response.headers.get("Location")
                        if not location or hop == MAX_REDIRECTS:
                            raise ArticleError("The article redirected too many times or returned an invalid redirect. Try its direct URL.")
                        try:
                            url = checked_url(str(url.join(URL(location))))
                        except (ValueError, UnicodeError) as exc:
                            if isinstance(exc, ArticleError):
                                raise
                            raise ArticleError("The article returned an invalid redirect. Try its direct URL.") from None
                        continue
                    if not 200 <= response.status < 300:
                        raise ArticleError(f"The site returned HTTP {response.status}. Try another publicly accessible article.")
                    if response.content_type not in {"text/html", "application/xhtml+xml"}:
                        raise ArticleError("The URL did not return an HTML article. Try a web page instead of a download.")
                    if response.headers.get("Content-Encoding", "identity").lower() != "identity":
                        raise ArticleError("This site did not offer an uncompressed HTML response. Try another article.")
                    if response.content_length is not None and response.content_length > MAX_BYTES:
                        raise ArticleError("The article page is over the 2 MB download limit. Try a smaller page.")
                    body = bytearray()
                    async for chunk in response.content.iter_chunked(65536):
                        body.extend(chunk)
                        if len(body) > MAX_BYTES:
                            raise ArticleError("The article page is over the 2 MB download limit. Try a smaller page.")
                    charset = response.charset
                    html = decode_html(body, charset) if charset else bytes(body)
                    return await asyncio.to_thread(extract_article, article_id, url, html)
    except TimeoutError:
        raise ArticleError("The article took longer than 12 seconds to load. Retry or use another URL.") from None
    except (aiohttp.ClientError, OSError):
        raise ArticleError("The article site could not be reached or verified. Check the URL or try another article.") from None


def decode_html(body, charset):
    try:
        return body.decode(charset, errors="replace")
    except (LookupError, ValueError):
        return bytes(body)


def relevant_excerpts(articles, issues):
    excerpts = []
    for article in articles:
        relevant = [issue.detail for issue in issues if not issue.source_ids or article.id in issue.source_ids]
        if not relevant:
            continue
        terms = {word for word in " ".join(relevant).lower().split() if len(word) >= 5}
        paragraphs = article.text.split("\n\n")
        ranked = sorted(paragraphs, key=lambda text: sum(word in text.lower() for word in terms), reverse=True)
        excerpts.append({"id": article.id, "text": "\n\n".join(islice(ranked, 3))[:3500]})
    return excerpts
