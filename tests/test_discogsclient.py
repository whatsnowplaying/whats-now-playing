#!/usr/bin/env python3
"""test the Discogs client's artist bio handling"""

from typing import Any

import pytest
import pytest_httpserver

import nowplaying.discogsclient

PLAINTEXT = "application/vnd.discogs.v2.plaintext+json"
ARTIST = {
    "id": 432778,
    "name": "Esquivel And His Orchestra",
    "profile": "Orchestra created in Mexico by [a182232], who then moved to the US.",
    "profile_plaintext": (
        "Orchestra created in Mexico by Juan Garcia Esquivel, who then moved to the US."
    ),
}


@pytest.mark.parametrize(
    "include_bio,expected",
    [(True, ARTIST["profile_plaintext"]), (False, "")],
)
@pytest.mark.asyncio
async def test_artist_bio_is_plaintext(
    httpserver: pytest_httpserver.HTTPServer,
    monkeypatch: pytest.MonkeyPatch,
    include_bio: bool,
    expected: str,
) -> None:
    """the artist bio is Discogs' plain-text rendering, with markup links resolved"""
    httpserver.expect_request("/artists/432778", headers={"Accept": PLAINTEXT}).respond_with_json(
        dict(ARTIST)
    )
    monkeypatch.setattr(
        nowplaying.discogsclient.AsyncDiscogsClient, "BASE_URL", httpserver.url_for("")
    )
    async with nowplaying.discogsclient.AsyncDiscogsClient("wnp-test", None) as client:
        artist = await client.artist(432778, include_bio=include_bio)
    assert artist is not None
    assert artist.profile_plaintext == expected


@pytest.mark.parametrize(
    "data,expected",
    [
        (ARTIST, ARTIST["profile_plaintext"]),
        # raw markup is never used as the bio
        ({"profile": ARTIST["profile"]}, ""),
        ({}, ""),
    ],
)
def test_artist_bio_from_plaintext_only(data: dict[str, Any], expected: str) -> None:
    """the bio comes only from Discogs' plain-text rendering"""
    assert nowplaying.discogsclient.DiscogsArtist(data).profile_plaintext == expected
