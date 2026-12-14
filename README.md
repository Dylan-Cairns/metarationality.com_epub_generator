# Metarationality.com ebook generator

This is a standalone fork of [Bystroushaak's Meaningness EPUB generator](https://github.com/Bystroushaak/meaningness.com_epub_generator), adapted for metarationality.com.

Takes a local mirror of the [metarationality.com](https://metarationality.com/) online
book, *In the Cells of the Eggplant* by David Chapman, and converts it into a
single epub, keeping the nested table of contents and inlining every image.
It includes the chapters currently listed in the site's book contents, including
unfinished sections; it does not supply unpublished parts of the book.

## Requirements

[uv](https://docs.astral.sh/uv/) and Python 3.11 or newer. Python dependencies
are handled by uv. The optional Makefile workflow also needs GNU Make and `wget`.

Optionally `calibre` (for the `ebook-convert` post-processing step).

## How to use

    uv run make.py --download

This works on Windows, macOS, and Linux. It downloads the table of contents and
its linked chapters into `./mirror/metarationality.com/`, then writes
`metarationality.epub`. Downloads are spaced one second apart; existing pages
and cached images are reused. Remove the mirror directory to fetch a fresh
snapshot. Images not already in the mirror are downloaded during conversion.

If uv is available as a Python module, use `python -m uv run make.py --download`.

To run the generator on an existing mirror directly:

    uv run make.py mirror/metarationality.com -o metarationality.epub

After `uv sync`, the `metarationality-epub` command accepts the same arguments.

Alternatively, on a system with GNU Make and wget:

    make epub

Optionally post-process it with calibre:

    make polish

`make help` lists the rest of the targets, and `make tools` says which of
`uv`, `wget` and `calibre` you are missing.

## What it does

* `index.html` is parsed for `<nav class="book-tree">`, which gives both the
  chapter list and the nesting used for the epub TOC.
* Every linked page is stripped of site chrome (header, footer, navigation,
  search, comment widgets, scripts).
* Images are embedded into the epub; remote ones are downloaded and cached in
  `./tmp_images/`.
* Chapters are declared as `application/xhtml+xml` so that strict readers
  accept them.

## What to do when it breaks

This is a parser strapped to an epub generator with duct tape, twigs and mud,
so it breaks whenever the site changes. Two things go wrong most often:

* **`No table of contents ...`** — the site's markup changed and
  the TOC parser in `parse_toc_entries()` / `_parse_index()` needs updating.
* **Missing chapters or empty pages** — the selectors in `extract_content()` are
  stripping too much (or too little).

Report the issue on github if you hit either.

## Development

    uv sync
    uv run ruff check make.py tests
    uv run black --check make.py tests
    uv run python -m unittest discover -s tests

The original Meaningness generator and its history are by
[Bystroushaak](https://github.com/Bystroushaak/meaningness.com_epub_generator).
The website content remains David Chapman's; generated books are for personal
offline reading.
