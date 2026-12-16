# User Track Requests

**What's Now Playing** has the ability to help manage requests that come
from Twitch users.

There are five types of requests: generic, twofers, roulette, ArtistQuery, and Gifwords:

- Generic requests are just that, user may request any track by
  specifying the artist and title.
- Twofers are requests where the artist is the currently playing artist
  and (optionally) a particular track may be selected. Twofers only work
  as Twitch Channel Point Redemptions, not as chat commands.
- Roulette requests will pick a random song from the specified
  playlist/crate as the request.
- ArtistQuery requests (such as `!hasartist`) answer in chat whether an
  artist is in the DJ's library. They are not added to the Requests queue
  and only work as chat commands, not as redemptions.
- Gifwords requests allow users to submit keywords and **What's Now Playing**
  will fetch a related GIF image to display.

[![Requests Integration settings](images/requests_generic.png)](images/requests_generic.png)

If **What's Now Playing** detects the song has been played, it will be
removed from the Requests queue.

## Using Twitch Chat for Requests

To enable Twitch chat to be used for requests:

1. Configure and enable Twitch Chat support.
2. Create a command that will be used for requests. The built-in
    `twitch/request.txt` template is an example.
3. Assign that command to the appropriate entry in the Requests
    settings in **What's Now Playing**. See later on below.

For non-roulette requests, artist and title information should be
entered on the chat line. For example:

```text
modernmeerkat: !request Blur - "Parklife"
modernmeerkatbot: Thanks @modernmeerkat! Your special request of "Parklife" by Blur has been noted!
```

## Supported Request Formats

The following formats are supported, either as a chat command or as the
optional text in a Twitch Channel Point Redemption:

- artist - title

[![Artist + Title request example](images/artist_title_request.png)](images/artist_title_request.png)

- artist - "title"

[![Artist + Title with quotes request example](images/artist_title_withquotes_request.png)](images/artist_title_withquotes_request.png)

- "title" - artist

[![Title + artist request example](images/title_artist_request.png)](images/title_artist_request.png)

- "title" by artist

[![Title by artist request example](images/title_by_artist_request.png)](images/title_by_artist_request.png)

- "title"

[![Title with quotesrequest example](images/just_title_request.png)](images/just_title_request.png)

Additionally, the following formats can be used to request a track for
someone else:

- artist - "title" for @username
- "title" by artist for @username

The username is saved with the request, shown in the `requestedfor` column
of the Requests window, and available to templates as `requestedfor`.

For Generic requests, if text doesn't match any of the formats above,
the entire input is treated as an artist name. For example:

[![Generic request example](images/generic_request.png)](images/generic_request.png)

For Twofers, anything else will be considered a track title since the
artist will always be the currently playing artist. Twofers are not
required to have additional input. In that case, the title will be
blank.

## Using Twitch Redemptions for Requests

To enable Twitch redemptions to be used for requests:

1. Configure and enable Twitch support. See [TwitchBot](output/twitchbot.md); a Client ID
   and Secret are optional.

2. Create a reward in the Twitch UI. Keep track of the
   _exact_ text used in the reward title.

3. If the channel redemption is not a roulette request, then the reward
   should take user input to provide the artist and title information.

4. Copy the exact text into the 'Redemption Text' field in the
    appropriate entry in the Requests settings in **What's Now
    Playing**.

    NOTE: **What's Now Playing** does not manage the Twitch-side Reward
    Requests Queue. You will still need to approve or refund channel
    points in the Twitch moderator panel.

## Configuring Requests

[![Request Settings](images/requests_settings.png)](images/requests_settings.png)

1. Under Streaming & Chat, select Requests.
2. On the **Settings** tab, enable Requests support
3. On the **Integration** tab, enable one or both of Twitch Channel Point
   Redemption Requests and Twitch Chat Requests depending upon your needs.
4. On the **Commands** tab, click Add Entry
5. Change the Chat Command to the Twitch Chat command in order to
   enable this Request via chat.
6. Put in the exact Twitch reward title in the Redemption Text field to
   enable this Request via channel points.
7. Select the mode as appropriate. By default, Generic will be used.
8. Fill in a displayname. This name will be shown to users when
   referencing requests of this type.
9. For roulette requests, enter the playlist or crate name in the
   Playlist File column. See below for more information.

## Roulette Playlists

In order for Roulette requests to work, **What's Now Playing** needs to
have a list of tracks to use. The name here should match the name that
your DJ software also uses:

- Serato (Legacy): The name of the crate or smart crate
- VirtualDJ: playlist name
- Traktor: playlist name
- DJUCED: playlist or smart playlist name

Roulette is not supported by the Serato 4+ source or by other input sources.

> NOTE: See the section on your particular DJ software for known
> caveats/issues.

If the random song picked is not desired (inappropriate, already played,
etc), you may force the software to re-pick:

1. Selecting the track in the Requests window.
2. Click Respin
3. Wait a few moments for the software to pick a new one. (It does not
   do it immediately.)
4. The track should get replaced with a different one.
5. If it is still not desired, repeat this process as many times as
   necessary.

The software will keep track of which artists have been played during
Roulette. It will try to avoid repeating the same artist in the same DJ
session. If it runs out or cannot pick one a non-duplicate fast enough,
it will still offer up a duplicate artist.

> NOTE: There is no notification to users that Respin has been selected.
>
> NOTE: For Traktor and VirtualDJ, Roulette requests require local
> files.

## Gifwords Requests

Gifwords requests allow viewers to submit keywords that **What's Now Playing** uses to fetch a related
GIF image. The GIF can then be displayed on stream via OBS or other streaming software.

### Configuring API Keys

To enable Gifwords requests, you need a Klipy API key:

- **Klipy**: <https://klipy.com/docs> - Free API

### Setup Instructions

1. Obtain an API key from Klipy (see link above)
2. Open Settings from the **What's Now Playing** icon
3. Select **Requests** from the **Streaming & Chat** section
4. On the **Settings** tab, paste your API key into the "Klipy API Key" field
5. On the **Commands** tab, configure a request entry (chat command or channel
   redemption) with GifWords mode
6. Users submit keywords via the configured command or redemption
7. The GIF is fetched and stored in the requests queue

### Displaying Gifwords in OBS

To display the fetched GIF on your stream, use the WebSocket template `ws-gifwords-fade.htm`:

1. In OBS, add a Browser Source
2. Set the URL to: `http://localhost:8899/ws-gifwords-fade.htm` (adjust port if needed)
3. The template automatically displays GIFs from the Gifwords queue with fade transitions
4. Gifwords are delivered via WebSocket, so the display updates in real-time as requests come in

> NOTE: Gifwords requests do not require track information - users only need to provide keywords
> describing the type of GIF they want.
