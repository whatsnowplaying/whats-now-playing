#!/usr/bin/env python3
"""test wikiclient Wikidata claim extraction"""

# pylint: disable=protected-access

import re

import pytest

import nowplaying.wikiclient

WIKIDATA_API = re.compile(r"^https://www\.wikidata\.org/w/api\.php\b.*")


def _claim(value: str, rank: str = "normal") -> dict:
    return {"mainsnak": {"datavalue": {"value": value}}, "rank": rank}


@pytest.mark.parametrize(
    "claims,expected",
    [
        (
            {
                "P434": [_claim("87c5dedd-371d-4a53-9f7f-80522fb7f3cb")],
                "P1953": [_claim("1373"), _claim("517951")],
                "P3192": [_claim("Björk")],
            },
            {
                "P434": ["87c5dedd-371d-4a53-9f7f-80522fb7f3cb"],
                "P1953": ["1373", "517951"],
                "P3192": ["Björk"],
            },
        ),
        (
            {"P3192": [_claim("ACDC"), _claim("AC/DC"), {"mainsnak": {"snaktype": "novalue"}}]},
            {"P3192": ["ACDC", "AC/DC"]},
        ),
        (
            {"P3192": [_claim("ACDC", rank="deprecated"), _claim("AC/DC")]},
            {"P3192": ["AC/DC"]},
        ),
        ({"P1953": [_claim("3857")]}, {"P1953": ["3857"]}),
    ],
)
@pytest.mark.asyncio
async def test_wikidata_info_extracts_claims(
    aiointercept_mock, claims: dict, expected: dict[str, list[str]]
) -> None:
    """P3192 (Last.fm ID) is kept alongside the MusicBrainz and Discogs claims"""
    aiointercept_mock.get(
        WIKIDATA_API, payload={"entities": {"Q42455": {"id": "Q42455", "claims": claims}}}
    )
    async with nowplaying.wikiclient.AsyncWikiClient(timeout=5) as client:
        result = await client._get_wikidata_info("Q42455", "en")

    assert result["claims"] == expected
