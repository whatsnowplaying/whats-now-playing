#!/usr/bin/env python3
"""bundled ws-* templates that name an image must display it"""

import json
import pathlib
import re

import pytest

TEMPLATEDIR = pathlib.Path(__file__).resolve().parent.parent / "nowplaying" / "templates"

# keyword in name/description -> (metadata stream field, images websocket category)
IMAGE_KEYWORDS: dict[str, tuple[str, str]] = {
    "cover": ("coverimage", "cover"),
    "fanart": ("artistfanart", "fanart"),
    "logo": ("artistlogo", "logo"),
    "banner": ("artistbanner", "banner"),
    "thumb": ("artistthumbnail", "thumbnail"),
}

METADATA_RE = re.compile(r"Template Metadata \([^)]*\):\s*(\{.*?\})\s*-->", re.DOTALL)
# HTML/CSS block comments and whole-line JS comments; inline // is left alone so ws:// URLs survive
COMMENT_RE = re.compile(r"<!--.*?-->|/\*.*?\*/|^\s*//[^\n]*", re.DOTALL | re.MULTILINE)


def _image_templates() -> list[tuple[str, str]]:
    """(template filename, keyword) for every bundled ws-* template that names an image"""
    cases = []
    for path in sorted(TEMPLATEDIR.glob("ws-*.htm")):
        content = path.read_text(encoding="utf-8")
        description = ""
        if match := METADATA_RE.search(content):
            description = json.loads(match.group(1)).get("description", "")
        haystack = f"{path.stem} {description}".lower()
        cases.extend((path.name, keyword) for keyword in IMAGE_KEYWORDS if keyword in haystack)
    return cases


def _uses_image(body: str, keyword: str) -> bool:
    """true if the body reads the image from the metadata stream or the images websocket"""
    field, category = IMAGE_KEYWORDS[keyword]
    body = COMMENT_RE.sub("", body)
    if field in body:
        return True
    category_re = re.compile(rf"category['\"]?\s*(?:===?|:)\s*['\"]{category}['\"]")
    return bool(category_re.search(body))


def test_bundled_ws_templates_built() -> None:
    """the generated templates must exist, or the parametrized test below checks nothing"""
    assert (TEMPLATEDIR / "ws-cover-title-artist.htm").exists(), (
        "run tools/build_templates.py to generate nowplaying/templates/ws-*.htm"
    )
    assert _image_templates()


@pytest.mark.parametrize(
    "body",
    [
        "<body><div id='title'></div><script>show(metadata.title);</script></body>",
        "<body><script>\n// metadata.coverimagebase64\nshow(metadata.title);\n</script></body>",
        "<body><!-- coverimage --><script>/* category === 'cover' */</script></body>",
    ],
    ids=["absent", "js-line-comment", "block-comments"],
)
def test_uses_image_rejects_body_without_image(body: str) -> None:
    """the matcher must not count a missing or commented-out image as used"""
    assert not _uses_image(body, "cover")


@pytest.mark.parametrize("template,keyword", _image_templates())
def test_bundled_ws_template_uses_named_image(template: str, keyword: str) -> None:
    """a template that mentions an image type in its name or description must display it"""
    content = (TEMPLATEDIR / template).read_text(encoding="utf-8")
    body = content[content.index("<body") :]
    assert _uses_image(body, keyword), (
        f"{template} mentions '{keyword}' but its body never uses {IMAGE_KEYWORDS[keyword][0]}"
    )
