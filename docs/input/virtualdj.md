# Virtual DJ

> NOTE: This source does not support Oldest mix mode.

## Instructions

[![Virtual DJ Source Selection](images/virtualdj-source-selection.png)](images/virtualdj-source-selection.png)

1. Open Settings from the **What's Now Playing** icon
2. Select Core Settings->Source from the left-hand column
3. Select VirtualDJ from the list of available input sources
4. Select Input Sources->VirtualDJ from the left-hand column

## Setup

[![Virtual DJ Settings](images/virtualdj-settings.png)](images/virtualdj-settings.png)

### Configure Directories

1. **History Directory** - Usually auto-detected as `Documents/VirtualDJ/History`
2. **Playlists Directory** - Usually auto-detected as `Documents/VirtualDJ/Playlists`
3. Use **Select Dir** buttons if paths need adjustment

### Database Settings

1. Click **Re-read Playlists** to build the track database
2. Set **Auto-refresh after (days)** for automatic database refreshes (default: 7 days)
3. **Use Remix Field** - Appends VirtualDJ's remix field to the title in parentheses (default: on)
4. **Artist Query Scope** - Choose **Entire Library** or **Selected Playlists** (comma-separated
   playlist names) for the `!hasartist` chat command

## Troubleshooting

### No Track Updates

- Check that History directory path is correct
- Ensure VirtualDJ is writing history files (play tracks long enough)

### No Enhanced Track Details

- Click **Re-read Playlists** to build database from VirtualDJ's collection

### Playlist Requests Not Working

- Ensure Playlists directory is correct
- Click **Re-read Playlists** after making playlist changes in VirtualDJ
- Playlist files only update when VirtualDJ is closed

### Changing Track Tags

If **What's Now Playing** acts erratically when changing track tags in VirtualDJ:

1. Pause **What's Now Playing** from the menu
2. Make your tag changes in VirtualDJ
3. Play the next track
4. Unpause **What's Now Playing**
