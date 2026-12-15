# Serato 4+

> Using older Serato versions? See [Serato 3.x](serato3.md)

## Setup

[![Serato Source Selection](images/serato4-source-selection.png)](images/serato4-source-selection.png)

1. Open Settings from the **What's Now Playing** icon
2. Select Core Settings->Source from the left-hand column
3. Select "Serato DJ" from the list of available input sources
4. Select Input Sources->Serato from the left-hand column

## Configuration

### Local Mode (Recommended)

[![Local Mode Settings](images/serato4-connection-local.png)](images/serato4-connection-local.png)

Select **Local** if **What's Now Playing** runs on the same computer as Serato:

* **Serato Directory**: The Serato library location, found automatically
* **Ignore Deck(s)**: Check any decks you want to skip (1, 2, 3, 4)
* **Require played flag**: When enabled (default), only tracks that Serato has marked as played
  are detected. Disable this if tracks are loaded onto a deck but are not being detected. Some
  Serato configurations do not set the played flag correctly. Requires a restart to take effect.

No other setup is required - the plugin finds your Serato library automatically.

Local mode supports both **Newest** (most recently started track) and **Oldest**
(longest-playing track) mix modes, selected from the **What's Now Playing** menu.

### Remote Mode

[![Remote Mode Settings](images/serato4-connection-remote.png)](images/serato4-connection-remote.png)

Select **Remote** if **What's Now Playing** runs on a different computer than Serato:

1. **In Serato**: Enable Live Playlists
   * Go to Setup → Expansion Pack tab
   * Check "Enable Live Playlists"
   * Click "Start Live Playlist" in the History panel

2. **In your web browser**: Make the playlist public
   * Serato opens your Live Playlist webpage
   * Click "Edit Details"
   * Change visibility to "Public"
   * Copy the playlist URL

3. **In What's Now Playing**:
   * Paste the URL into the URL field
   * Set polling interval (30 seconds is recommended). The interval is kept between
     10 seconds (serato.com limits how often the page can be read) and 60 seconds

> **Note:** Remote mode only provides artist and title information.

## Artist Query Configuration

[![Library and Query Settings](images/serato4-libandquery.png)](images/serato4-libandquery.png)

The Serato plugin supports artist-based library queries for the `!hasartist` Twitch chat command.

### Artist Query Scope

Choose where **What's Now Playing** searches for artists:

* **Entire Library**: Searches all tracks in your Serato library
* **Selected Playlists**: Searches only specific crates (enter comma-separated crate names in the field)

### Library Paths (Auto-Discovered)

Library paths are automatically discovered from Serato's database. All external drives and music
collections that Serato knows about will be used for artist queries automatically. No manual
configuration is needed.

## Troubleshooting

### No tracks detected and the Serato Directory field is empty

* Make sure Serato DJ Pro/Lite 4.0+ is installed
* Run Serato at least once after installation
* Restart **What's Now Playing**

### Tracks not showing up

* Make sure tracks are actually playing (not just loaded)
* Check that your crossfader isn't cutting off the track
* Verify your DJ controller is working properly in Serato
* If tracks are loaded but never detected, try disabling **Require played flag** in the
  Connection settings. Some Serato configurations do not set this flag correctly.

### Tracks updating slowly

* Go to Settings → Quirks
* Enable "Use Polling Observer"
* Set polling interval to 1.0 seconds
