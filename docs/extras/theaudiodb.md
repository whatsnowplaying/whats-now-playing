# TheAudioDB

TheAudioDB is a community-driven database of artist information and images.

## What TheAudioDB Provides

* Artist banners
* Artist fan art (background images)
* Artist logos
* Artist thumbnails
* Artist websites and social media links
* Artist biographies
* Album cover art

## Requirements

[TheAudioDB](https://www.theaudiodb.com) needs an API key. What's Now Playing fills in
TheAudioDB's public free key, so it works without signing up. The free key is limited to
30 requests per minute and some lookups return fewer results. A
[premium key](https://www.theaudiodb.com/pricing) raises those limits.

If the API key field is left empty, TheAudioDB lookups are skipped.

## Setup

[![TheAudioDB Settings](images/theaudiodb.png)](images/theaudiodb.png)

> **Note**: TheAudioDB settings are under **Artist Data** in the Settings menu.

### Getting an API Key

The free key is already filled in, so no steps are needed to start. For higher limits:

1. Upgrade to premium at <https://www.theaudiodb.com/pricing>
2. Copy the premium API key from your TheAudioDB user profile
3. Paste it into the **TheAudioDB API Key** field in What's Now Playing, replacing the free key

### Content Options

Once enabled and an API key is entered, select what to download:

* **Biography** — artist background text
* **Banners** — wide horizontal artist banner images
* **Cover Art** — album artwork fetched by artist and album name. Skipped when cover art is already
  embedded in the track file. Requires the track's album tag to be set.
* **Fanart** — large background/fan art images
* **Logos** — artist logo graphics
* **Thumbnails** — artist photos and thumbnails
* **Websites** — artist URLs and social media links

Enable only what your templates actually use.

### Biography Language

When Biography is enabled, you can set a preferred **Language ISO Code** (e.g. `EN`, `DE`, `FR`).
Enable **Fallback to EN** to use the English biography when your preferred language is not available.

## How Matching Works

TheAudioDB first attempts to look up the artist by **MusicBrainz Artist ID**. If no MBID is
present in the track tags, it falls back to a text search by artist name. The MBID path
is more accurate and avoids collisions between artists who share a name.

## Troubleshooting

### No results returned

* Verify the API key field is not empty. The free key is shown in the description on the
  settings page
* If you use a premium key, verify it is correct and your premium subscription is active
* Check that the artist exists on [TheAudioDB.com](https://www.theaudiodb.com) by searching manually

### Wrong artist returned

* This typically happens with the name-based fallback when multiple artists share a name
* Add MusicBrainz Artist IDs to your tracks via audio recognition (Recognition settings)
  to use the more accurate MBID lookup path

### No biography or images despite correct match

* Not all artists in TheAudioDB have complete information; this is community-contributed content
* Check the artist page on TheAudioDB.com to confirm the content exists there
