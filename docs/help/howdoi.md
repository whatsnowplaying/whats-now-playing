# How Do I

## Improve Results (cover art, biography, etc)

See the page on [Accuracy](accuracy.md)

## Add a Twitch `!song` command alongside `!track`?

The Twitch commands are all read directly from template files:

1. In Streaming & Chat → Twitch, open the Chat tab and click the announce **Template**
   button. Pick `twitch/track.txt` and click **Customize a Copy**.
2. Rename the copy, `Documents/WhatsNowPlaying/templates/twitch/track.txt`, to `song.txt`.
   See [Adding New Commands](../output/twitchbot.md#adding-new-commands)
3. Restart **What's Now Playing**
4. Go into Streaming & Chat → Twitch, open the Chat tab, and set the permissions as required.

## Change the time Twitch announcements happen?

Under Streaming & Chat → Twitch on the Chat tab there is an 'Announce Delay' field that
takes number of seconds to wait before announcing to chat. To things to
keep in mind:

1. It takes partial seconds, so .5 would be half of a second.
2. This delay is **in addition** to the write delay under General.
   Therefore if Write Delay is 5 seconds and Twitch Chat Announce Delay
   is 5 seconds, it should be approximately 10 seconds from the track
   being switched out before the message goes out.

## Put artist biographies in Twitch chat?

1. Enable [Twitchbot](../output/twitchbot.md)
2. Enable one of the [Artist Extras](../extras/index.md) that supports
   biographies.
3. If your track metadata only has artist and title, you may need to
   [Enable Recognition](../recognition/index.md)
4. Edit your Twitch Chat announce template to include either
   `{{ artistshortbio }}` or `{{ artistlongbio }}`
5. Restart **What's Now Playing**

## Put artist graphics on my OBS/SLOBS/SE.Live/etc?

Configure a `Browser Source` for your scene and put in one of the
Supported URLs that is listed on the [Webserver](../output/webserver.md)
page.

## Stop autoposting the track info in Twitch chat?

1. Under Streaming & Chat → Twitch on the Chat tab, set the Track Announce template to be empty.
2. Save

## Back up my settings or transfer them to a new machine?

1. On the source machine, open Core Settings → Updates & Backup
2. Click **Export Configuration** and save the JSON file somewhere safe
3. On the destination machine, open Core Settings → Updates & Backup
4. Click **Import Configuration** and select the JSON file
5. **What's Now Playing** closes after a successful import; start it again

File paths whose folder doesn't exist on the new machine are skipped automatically. A
warnings file listing any paths that need to be reconfigured manually is created next to
the import file (importing `settings.json` creates `settings_import_warnings.txt`).

> [!WARNING]
> The exported file contains API keys, passwords, and other sensitive data.
> Store it securely and delete it when no longer needed.

## Set up the Guess Game?

1. Make sure [TwitchBot](../output/twitchbot.md) is configured and connected
2. Make sure the [Webserver](../output/webserver.md) is enabled
3. Open Streaming & Chat → Guessgame and configure to your liking, then Save
4. Open Streaming & Chat → Twitch, go to the Chat tab, and set permissions for the
   `guess` and `mypoints` commands (they are disabled by default)
5. Enable the game from the menu bar (macOS) or system tray (Windows and Linux) by
   clicking **Guess Game**
6. To show the game state in OBS, add a Browser source pointed at
   `http://localhost:8899/guessgame/guessgame.htm`
7. To show leaderboards, add a Browser source pointed at
   `http://localhost:8899/guessgame/guessgame-leaderboard.htm?type=session`
   or `?type=all_time`

See the full [Guess Game](../output/guessgame.md) documentation for scoring,
templates, and customization options.

## Show the Guess Game online at whatsnowplaying.com?

1. Under Output & Display → Charts, the **Secret**
   field is filled in automatically with an anonymous key; claim it at
   <https://whatsnowplaying.com> to attach it to your account
2. Make sure **Link streaming platform account (Twitch) to charts profile** is checked
3. Make sure the Guess Game is enabled (see above)
4. Under Streaming & Chat → Guessgame → Advanced, ensure
   **Send game state to charts server (for live display on profile)** is checked
5. Your game board will be at
   `https://whatsnowplaying.com/guessgame/(your-twitch-username)`

## Speed up track changes by disabling artist extras?

Artist extras (biographies, images, etc.) make network calls to external services
on every track change, which can add several seconds of delay. To disable them:

1. To turn them all off, open Artist Data → Artist Extras and uncheck **Enabled**
2. To turn off individual services, open each one under Artist Data (Discogs,
   fanart.tv, Last.fm, TheAudioDB, Wikimedia) and uncheck its enable checkbox
3. Save

If you only use artist extras for specific outputs (e.g. a biography in Twitch chat
but not in OBS), you can leave just that one service enabled and disable the rest to
reduce the number of API calls made per track.
