import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from lxml import etree

from make import BOOK_IDENTIFIER
from make import BOOK_TITLE
from make import PROJECT_URL
from make import MetarationalityEbook
from make import _mirror_path
from make import download_mirror


class GeneratorTests(unittest.TestCase):
    def test_source_urls_map_to_mirror_files(self):
        for url in (
            "/introduction",
            "introduction.html",
            "https://metarationality.com/introduction#learning",
        ):
            self.assertEqual(_mirror_path(url), "introduction.html")
        self.assertEqual(_mirror_path("/"), "index.html")
        self.assertEqual(_mirror_path("/section/"), "section/index.html")
        self.assertIsNone(_mirror_path("https://meaningness.com/introduction"))
        self.assertIsNone(_mirror_path("mailto:author@example.com"))

    def test_book_from_raw_or_wget_navigation(self):
        for converted in (False, True):
            with (
                self.subTest(converted=converted),
                tempfile.TemporaryDirectory() as tmp,
            ):
                root = Path(tmp)
                first = "first.html" if converted else "/first"
                second = "second.html" if converted else "/second"
                (root / "index.html").write_text(
                    f'<nav class="book-tree"><ul><li><a href="{first}">First</a>'
                    f'<ul><li><a href="{second}">Second</a></li></ul></li></ul></nav>',
                    encoding="utf-8",
                )
                (root / "first.html").write_text(
                    "<html><head><title>First | Meta-rationality</title></head>"
                    "<body><header>Site banner</header><main><h1>First</h1>"
                    '<p id="detail">First chapter text.</p>'
                    '<a href="https://metarationality.com/second#detail">Second</a>'
                    '<a href="https://meaningness.com/foo">External</a>'
                    '<a href="/missing#details">Web only</a>'
                    '<img src="/images/test.svg" srcset="/images/other.svg 2x">'
                    '<aside id="sidebar">Site sidebar</aside></main></body></html>',
                    encoding="utf-8",
                )
                (root / "second.html").write_text(
                    "<html><head><title>Second | Meta-rationality</title></head>"
                    '<body><main><h1>Second</h1><p id="detail">Second chapter.</p>'
                    '<a href="#detail">Local</a></main></body></html>',
                    encoding="utf-8",
                )
                (root / "images").mkdir()
                (root / "images/test.svg").write_text(
                    '<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8"
                )
                entries = MetarationalityEbook.parse_toc_entries(root)
                self.assertEqual(
                    entries, [(0, "first.html", "First"), (1, "second.html", "Second")]
                )
                with patch("make.requests.Session") as session:
                    download_mirror(root)
                    session.return_value.__enter__.return_value.get.assert_not_called()
                book = MetarationalityEbook(root, root / "cache")
                output = root / "test.epub"
                book.generate_ebook(output)
                with ZipFile(output) as archive:
                    metadata = archive.read("EPUB/content.opf").decode()
                    self.assertIn(BOOK_TITLE, metadata)
                    self.assertIn(BOOK_IDENTIFIER, metadata)
                    self.assertIn("https://metarationality.com/", metadata)
                    self.assertIn(PROJECT_URL, metadata)
                    content = archive.read("EPUB/part-000.xhtml")
                    doc = etree.fromstring(content)
                    for name in archive.namelist():
                        if name.endswith((".xhtml", ".opf", ".ncx", ".svg")):
                            etree.fromstring(archive.read(name))
                    text = content.decode()
                    self.assertNotIn("Site sidebar", text)
                    self.assertNotIn("Site banner", text)
                    self.assertNotIn("srcset", text)
                    self.assertIn("https://meaningness.com/foo", text)
                    self.assertIn("https://metarationality.com/missing#details", text)
                    self.assertIn("EPUB/images/test.svg", archive.namelist())
                    ids = doc.xpath("//@id")
                    self.assertEqual(len(ids), len(set(ids)))
                    for href in doc.xpath("//@href"):
                        if href.startswith(("#", "part-000.xhtml#")):
                            self.assertIn(href.partition("#")[2], ids)

    def test_merged_pages_keep_footnotes_and_named_anchors_separate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text(
                '<nav class="book-tree"><ul>'
                '<li><a href="/first">First</a></li>'
                '<li><a href="/second">Second</a></li></ul></nav>',
                encoding="utf-8",
            )
            (root / "first.html").write_text(
                "<html><head><title>First | Meta-rationality</title></head><body>"
                '<main><h1>First</h1><p id="detail">First text'
                '<a id="fn_mark_1" href="#fn_1">1</a></p>'
                '<p><span id="gloss0">First gloss '
                "<a href=\"#detail\" onclick=\"glosspop('term', 'gloss0'); "
                'return false;">term</a></span></p>'
                '<ol><li id="fn_1">First note <a href="#fn_mark_1">back</a></li></ol>'
                '<a name="legacy">Named</a><a href="#legacy">Go named</a>'
                '<a href="second#missing">Missing target fragment</a>'
                "</main></body></html>",
                encoding="utf-8",
            )
            (root / "second.html").write_text(
                "<html><head><title>Second | Meta-rationality</title></head><body>"
                '<main><h1>Second</h1><p id="detail">Second text'
                '<a id="fn_mark_1" href="#fn_1">1</a></p>'
                '<p><span id="gloss0">Second gloss '
                "<a href=\"#detail\" onclick=\"glosspop('term', 'gloss0'); "
                'return false;">term</a></span></p>'
                '<ol><li id="fn_1">Second note <a href="#fn_mark_1">back</a></li></ol>'
                '<a href="#legacy">Missing local anchor</a>'
                '<a href="first#fn_mark_1">Encoded-ish cross note</a>'
                "</main></body></html>",
                encoding="utf-8",
            )
            book = MetarationalityEbook(root, root / "cache")
            output = root / "test.epub"
            book.generate_ebook(output)
            with ZipFile(output) as archive:
                doc = etree.fromstring(archive.read("EPUB/part-000.xhtml"))
            ids = set(doc.xpath("//@id"))
            names = set(doc.xpath("//@name"))
            self.assertEqual(len(ids), len(doc.xpath("//@id")))
            self.assertTrue(ids.isdisjoint(names))
            self.assertIn("s-first--fn_1", ids)
            self.assertIn("s-second--fn_1", ids)
            self.assertIn("s-first--fn_mark_1", ids)
            self.assertIn("s-second--fn_mark_1", ids)
            self.assertIn("s-first--legacy", names)
            hrefs = doc.xpath("//@href")
            self.assertIn("#s-first--fn_1", hrefs)
            self.assertIn("#s-second--fn_1", hrefs)
            self.assertIn("#s-first--fn_mark_1", hrefs)
            self.assertIn("#s-second--fn_mark_1", hrefs)
            self.assertIn("#s-first--legacy", hrefs)
            self.assertIn("part-000.xhtml#s-first--fn_mark_1", hrefs)
            self.assertIn("part-000.xhtml#s-second", hrefs)
            onclicks = doc.xpath("//@onclick")
            self.assertIn(
                "glosspop('term', 's-first--gloss0'); return false;", onclicks
            )
            self.assertIn(
                "glosspop('term', 's-second--gloss0'); return false;", onclicks
            )
            self.assertNotIn("glosspop('term', 'gloss0'); return false;", onclicks)


if __name__ == "__main__":
    unittest.main()
