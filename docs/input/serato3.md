# Serato 3.x (Legacy)

> Using Serato 4.0+? See the new [Serato 4+](serato.md) plugin
> NOTE: Both Serato DJ Pro and Serato DJ Lite legacy versions are supported.

Serato is a commercial software package that runs on Mac OS X and
Windows. **What's Now Playing** has two modes with which it may use
Serato as an input: Local and Remote.

In Local mode, **What's Now Playing** will read the local session data
on your computer directly. This mode has much more data available to use
but requires **What's Now Playing** to run on the DJ computer.

In Remote mode, **What's Now Playing** will read [Serato Live
Playlists](https://support.serato.com/hc/en-us/articles/228019568-Live-Playlists)
over the Internet. This mode allows for **What's Now Playing** to run on
a different computer than the DJ computer, but does not have as much
data available.

## Instructions

[![Serato Source Selection](images/serato3-source-selection.png)](images/serato3-source-selection.png)

1. Open Settings from the **What's Now Playing** icon
2. Select Core Settings->Source from the left-hand column
3. Select Serato (Legacy) from the list of available input sources
4. Select Input Sources->Serato (Legacy) from the left-hand column
5. From there, you have two tabs.

### Connection Tab

#### Local Mode

[![Local Mode Settings](images/serato3-connection-local.png)](images/serato3-connection-local.png)

When Local Mode is active, the **What's Now Playing** app runs on the
same machine as Serato. Set **Serato Directory** to Serato's
directory, usually `Music/_Serato_`. This method is the recommended
installation as much more information is available and significantly
improves **What's Now Playing**'s correctness.

Ignore Deck(s) allows for tracks on these deck(s) to be ignored.

#### Remote Mode

[![Remote Mode Settings](images/serato3-connection-remote.png)](images/serato3-connection-remote.png)

Remote mode is useful when the streaming computer is not the same as the
Serato DJ computer by utilizing Serato Live Playlists. It should be only
used when **What's Now Playing**'s web server mode also cannot be used.

> NOTE: This mode does not support Oldest mix mode.

1. In Serato, make sure you enable Live Playlists and start a new session.
   From the [Serato website](https://support.serato.com/hc/en-us/articles/228019568-Live-Playlists):

> "To enable the Live Playlists feature, go to the Expansion Pack tab on
> the Setup screen and check the Enable Live Playlists option. Once
> enabled, the Start Live Playlist button is now displayed in the
> History panel. Click this to start and stop your Live Playlist
> session."

1. Once a new playlist session is started, Serato will automatically open
   your web browser to your Live Playlist. **IMPORTANT:** You will need to
   select "Edit Details" on the Live Playlist webpage and change your
   playlist to "Public", or else the **What's Now Playing** app will not be
   able to retrieve any song data. The webpage does not need to remain
   open. So you can close it once you ensure that the playlist has been
   made public.

2. Copy the Live Playlist URL from your web browser.

3. In **What's Now Playing**, select **Remote** on the Connection tab, paste
   the URL into the **URL** field, and set the **Polling Interval** (in
   seconds, default 10). Click Save.

Be aware that as of this writing (2021-03-05), the only information
available via Live Playlists is the artist and the title due to
limitations in Serato's offering.  If you have the capability to use Local
Mode, that provides a much richer set of data.

### Library and Query

[![Library and Query Settings](images/serato3-libandquery.png)](images/serato3-libandquery.png)

This tab controls how the !hasartist command functions, either the entire database
or one or more crates.

Additionally, if you have additional locations where Serato crates and smart crates are located.

## Smart Crates

**What's Now Playing** supports Serato Smart Crates in addition to normal crates, but
with limitations on which filters work.  The full filter list is not supported in
order to keep the RAM requirements lower.

### Supported Filters

These smart crate filters work with **What's Now Playing**:

- Song (title)
- Artist
- Album
- Filename
- Composer
- Key
- BPM

### Unsupported Filters

These common smart crate filters do NOT work:

- Year
- Genre
- Plays
- Added Date
- Last Played
- Length/Duration
- Bitrate
- Comment
- Grouping
- Label
- Remixer

Smart crates using unsupported filters will skip those rules but still apply any supported rules in the same crate.

### Multiple Libraries

Smart crates work across all your configured library paths, including external drives.
However you *MUST* configure those paths in the additional library paths, as documented above.
