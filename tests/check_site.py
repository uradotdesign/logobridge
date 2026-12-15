"""Check the generated site without making network requests."""

import re
import struct
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urljoin, urlsplit
from xml.etree import ElementTree
from zipfile import ZipFile

SITE = Path(sys.argv[1] if len(sys.argv) > 1 else "_site")
ORIGIN = "https://" + (SITE / "CNAME").read_text().strip()
PAGES = {"/": "en", "/de/": "de", "/404.html": "en"}


def local_file(url):
    path = urlsplit(url)
    assert not path.scheme and not path.netloc, f"Remote resource {url}"
    file = SITE / path.path.lstrip("/")
    if file.is_dir():
        file /= "index.html"
    assert file.is_file(), f"Missing {file}"
    return file


class Page(HTMLParser):
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.tags = []
        self.formats = {}
        self.current_zip = None
        self.feed(local_file(path).read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        assert tag not in {"script", "iframe", "form", "object", "embed", "style"}, tag
        assert not any(key.startswith("on") for key in attrs), attrs
        for key in ("src", "poster"):
            if key in attrs:
                local_file(urljoin(self.path, attrs[key]))
        if tag == "img":
            assert {"alt", "width", "height"} <= attrs.keys(), attrs
            if self.current_zip:
                assert attrs["src"] == f"/assets/img/{self.current_zip.stem}.png", attrs
        if tag == "a" and "download" in attrs:
            self.current_zip = local_file(attrs["href"])
            assert attrs["download"] == f"logobridge-{int(self.current_zip.stem):02}.zip"
        if tag == "link" and attrs["rel"] not in {"canonical", "alternate"}:
            local_file(urljoin(self.path, attrs["href"]))
        self.tags.append((tag, attrs))

    def handle_data(self, text):
        if self.current_zip and self.tags[-1][1].get("class") == "formats" and text.strip():
            self.formats[self.current_zip] = set(text.split(" · "))

    def handle_endtag(self, tag):
        if tag == "a":
            self.current_zip = None

    def select(self, tag):
        return [attrs for name, attrs in self.tags if tag == name]

    def check(self, lang):
        assert self.select("html") == [{"lang": lang}]
        assert len(self.select("main")) == len(self.select("h1")) == 1
        ids = [attrs["id"] for _, attrs in self.tags if "id" in attrs]
        assert len(ids) == len(set(ids)), f"Duplicate ID on {self.path}"
        for link in self.select("a"):
            href = link["href"]
            if href.startswith("#"):
                assert href[1:] in ids, href
            elif not href.startswith(("mailto:", "https://")):
                local_file(urljoin(self.path, href))

        meta = {a.get("name", a.get("property")): a.get("content") for a in self.select("meta")}
        assert meta["og:url"] == ORIGIN + self.path
        assert meta["og:locale"].startswith(lang + "_")
        assert meta["description"] == meta["og:description"] == meta["twitter:description"]
        assert meta["og:title"] == meta["twitter:title"]
        assert meta["og:image"] == meta["twitter:image"] == ORIGIN + "/assets/img/share.png"
        assert meta["og:image:alt"] == meta["twitter:image:alt"]
        links = self.select("link")
        if self.path == "/404.html":
            assert meta["robots"] == "noindex"
            return
        mail = [urlsplit(a["href"]) for a in self.select("a") if a["href"].startswith("mailto:")]
        assert len(mail) == 2 and all(link.path == "hi@ura.design" for link in mail)
        drafts = [parse_qs(link.query) for link in mail if link.query]
        assert len(drafts) == 1 and set(drafts[0]) == {"subject", "body"}
        assert len(self.select("summary")) == len(self.select("details")) >= 3
        assert [a["href"] for a in links if a["rel"] == "canonical"] == [meta["og:url"]]
        assert {a["hreflang"]: a["href"] for a in links if "hreflang" in a} == {
            "en": ORIGIN + "/", "de": ORIGIN + "/de/", "x-default": ORIGIN + "/"
        }
        downloads = [a["href"] for a in self.select("a") if "download" in a]
        assert len(downloads) == len(archives)
        assert self.formats == formats, f"Missing or mislabeled downloads on {self.path}"
        for archive in archives:
            assert f"logo-{archive.stem}" in ids


archives = set((SITE / "assets/logos").glob("*.zip"))
formats = {}
assert {SITE / f"assets/logos/{i}.zip" for i in range(1, 45)} <= archives
for archive in archives:
    with ZipFile(archive) as bundle:
        assert bundle.testzip() is None, archive
        formats[archive] = {Path(f.filename).suffix[1:].upper() for f in bundle.infolist() if not f.is_dir()}
        assert {"SVG", "PNG"} <= formats[archive], archive

for path, language in PAGES.items():
    Page(path).check(language)
    print(f"Checked {path}")

assert set(SITE.rglob("*.html")) == {local_file(path) for path in PAGES}
assert not list(SITE.rglob("*.js"))
for css in SITE.rglob("*.css"):
    text = css.read_text(encoding="utf-8")
    assert "@import" not in text
    for url in re.findall(r"""url\(['"]?([^'")]+)""", text):
        local_file(urljoin("/" + css.relative_to(SITE).as_posix(), url))

assert struct.unpack(">II", local_file("/assets/img/share.png").read_bytes()[16:24]) == (1200, 630)
assert f"Sitemap: {ORIGIN}/sitemap.xml" in local_file("/robots.txt").read_text()
sitemap = ElementTree.parse(local_file("/sitemap.xml"))
assert {el.text for el in sitemap.findall(".//{*}loc")} == {ORIGIN + "/", ORIGIN + "/de/"}
feed = ElementTree.parse(local_file("/feed.xml"))
assert len(feed.findall("./channel/item")) == len(archives)
print(f"Checked metadata, local assets, feeds and {len(archives)} downloads")
