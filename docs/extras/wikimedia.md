# Wikimedia

Wikimedia provides artist biographies and images sourced from Wikipedia and Wikimedia Commons.
No API key is required.

## What Wikimedia Provides

* Artist biographies (from Wikipedia)
* Artist images (fan art, thumbnails from Wikimedia Commons)
* Artist websites: the artist's Discogs and Last.fm pages, taken from Wikidata

Wikimedia always adds those two pages to `artistwebsites` when Wikidata has them. The Last.fm
page is skipped when Wikidata lists more than one current Last.fm name for the artist, since there is no
telling which one other services link to. As with every service, they are dropped when the file has
its own website tags, unless the **Artist Websites** checkbox under **Recognition & Replacement** is on.

## Requirements

Wikimedia identifies artists by looking for a **Wikidata URL** in the artist's website list.
This URL can come from a `website` tag embedded in the music file, or from the **MusicBrainz**
plugin, which extracts Wikidata links from MusicBrainz artist relationship data. If no Wikidata
URL is present in the artist information, the lookup is skipped.

For best results, enable MusicBrainz alongside Wikimedia.

## Setup

[![Wikimedia Settings](images/wikimedia.png)](images/wikimedia.png)

> **Note**: Wikimedia settings are under **Artist Data** in the Settings menu.

Wikimedia is enabled by default and requires no API key or account.

### Content Options

* **Fanart** — larger images from Wikimedia Commons
* **Thumbnails** — smaller images from Wikimedia Commons
* **Websites** — has no effect; the pages listed above are always added
* **Biography** — Wikipedia article text

Enable only what your templates actually use.

### Biography Language

When Biography is enabled, set a **Language ISO Code** (e.g. `EN`, `DE`, `FR`) to request
the Wikipedia article in that language. Enable **Fallback to EN** to use the English article
when your preferred language is not available.

## Troubleshooting

### No results returned

* Confirm the file has a Wikidata `website` tag or that MusicBrainz is enabled. Wikimedia
  needs a Wikidata URL in the artist's website list, and all Artist Extras plugins run at the
  same time, so links found by Discogs, TheAudioDB or the others arrive too late for it. If the
  file has other website tags, MusicBrainz's Wikidata link is only added when **Artist Websites**
  under **Recognition & Replacement** is on
* Check that the artist has a Wikipedia article

### No biography despite a match

* Not all Wikidata entries link to a Wikipedia article in your preferred language
* Enable **Fallback to EN** to broaden coverage
