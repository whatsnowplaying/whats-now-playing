# Traktor

> NOTE: This source does not support Oldest mix mode.

Traktor support combines Icecast streaming with local database enhancement
to provide rich track information and playlist access.

## How It Works

1. **Traktor broadcasts** basic track info (artist/title) via Icecast stream
2. **What's Now Playing** receives the Icecast stream
3. **Database lookup** enriches the basic stream data with full track details from your Traktor collection
4. **Enhanced track details** include album, filename, and other details not available in the stream

## Instructions

[![Traktor Source Selection](images/traktor-source-selection.png)](images/traktor-source-selection.png)

1. Open Settings from the **What's Now Playing** icon
2. Select Core Settings->Source from the left-hand column
3. Select Traktor from the list of available input sources

## Setup

### Step 1: Configure Traktor Broadcasting

In Traktor's Preferences, go to Broadcasting:

[![icecast-traktor-preferences.png](images/icecast-traktor-preferences.png)](images/icecast-traktor-preferences.png)

Under Server Settings:

1. **Address**: 127.0.0.1 (same machine) or IP of **What's Now Playing** machine
2. **Port**: Match the port set in **What's Now Playing** (default: 8000)
3. **Format**: Ogg Vorbis, 11025 Hz, 32 kBit/s

### Step 2: Activate Broadcasting

In Traktor's main interface:

[![icecast-traktor-activate.png](images/icecast-traktor-activate.png)](images/icecast-traktor-activate.png)

1. Click the reel icon (labeled 1)
2. Click the antenna icon (labeled 2)
3. Antenna should turn solid color (flashing = connection problem)

### Step 3: Configure What's Now Playing

[![Traktor Settings](images/traktor.png)](images/traktor.png)

1. Select Input Sources->Traktor from the left-hand column
2. Set the **Icecast Port** to match what you'll configure in Traktor (default: 8000)
3. **Browse** for your Traktor `collection.nml` file
   - The path varies by version. Common locations:
     - Traktor Pro 3: `Documents/Native Instruments/Traktor Pro 3/`
     - Traktor Pro 4: `Documents/Native Instruments/Traktor Pro 4/`
   - If you're not sure, search your Documents folder for `collection.nml`
4. Click **Re-read** to build the database (may take time for large collections)
5. Set **Auto-refresh after (days)** for automatic database refreshes (default: 7 days)
6. Optionally set **Artist Query Scope** to **Entire Library** or **Selected Playlists**
   (comma-separated playlist names) for the `!hasartist` chat command

## Troubleshooting

- **No enhanced track details**: Check that collection.nml path is correct and Re-read completed
- **Connection issues**: Verify port numbers match between Traktor and **What's Now Playing**
- **Slow database building**: Normal for large collections (10,000+ tracks)
- **Titles arrive but artists are missing**: Traktor sometimes broadcasts only
    the track title, leaving the artist out of the stream entirely, even though
    its own browser shows one. This has been seen on both Traktor 3 and 4 with
    fully tagged files, and **What's Now Playing** cannot recover a field that
    was never sent. Restarting the broadcast sometimes clears it and quitting
    and relaunching Traktor usually does, but neither is reliable. Once a
    broadcast session starts without artists, every track in that session is
    affected, so reconnecting is worth trying before a relaunch
