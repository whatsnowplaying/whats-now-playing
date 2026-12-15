# TwitchBot

**What's Now Playing** integrates with Twitch with channel point
redemptions and chat. They may be run independently or run both at
the same time.

## Twitch Chat Support

The chat bot can announce new tracks automatically and respond to viewer
commands such as `!track`, `!trackdetail`, and any custom commands you create.

For example, in chat, if the user types:

``` text
!track
```

**What's Now Playing** will read the `twitch/track.txt` template and
expand any template values in it. The Twitchbot settings section sets
permissions for commands.

Additionally, the Twitchbot can send an announcement template to chat
when **What's Now Playing** detects a song change or when a track
Request has been fulfilled.

## Twitch Channel Point Redemptions

Currently, channel point redemptions allow for users to request songs,
either by artist/title or picking a random song in a 'roulette' mode
when that redemption is tied to a supported DJ's software
crate/playlist. For more information see [Requests](../requests.md).

## Authentication

**What's Now Playing** uses OAuth2 authentication for secure integration
with Twitch.  For redemptions,
you will need to authenticate against your own account.  For the chat bot,
you can either use your
account or create and use another account.

### Setup Process

1. **Create Bot Account** (Optional but recommended)

   1. Follow the Twitch process for creating a new account.
   2. On the new account, be sure to enable:

      * Multiple logins per email
      * Two-factor authentication (2FA)

   ![Account Settings for bots](images/twitchbot-account-settings.png)

2. **Register Application on Twitch** (Optional)

   Only needed if the web server is not on port 8899 or you want to use your own
   Twitch application.

   1. Go to [Twitch Developer Console](<https://dev.twitch.tv/console>)
   2. Click Login in the upper right
   3. Click on "Your Console" in the upper right
   4. Click on "Applications"
   5. Click on "Register Your Application"
   6. **Name**: Choose a descriptive name (e.g., "YourChannel Now Playing Bot")
   7. **OAuth Redirect URLs**: Enter **both** redirect URIs, replacing `8899` with your web server port:
      * `http://localhost:8899/twitchredirect` (used for channel point redemptions)
      * `http://localhost:8899/twitchchatredirect` (used for chat bot)
   8. **Category**: Chat Bot
   9. Click "Create"
   10. Click on "Manage" and save a copy of the **Client ID**
   11. Click on "New Secret" and save a copy of the **Client Secret**

3. **Configure What's Now Playing**

![What's Now Playing's Twitch auth panel](images/twitchbot_auth.png)

   1. Open Settings from the **What's Now Playing** icon
   2. Select **Twitch** from the **Streaming & Chat** section, then the **Settings** tab
   3. Check **Enable Twitch** and fill in the information:

      * **Channel**: Your Twitch channel name (where you want to monitor/send messages)
      * **Client ID** and **Client Secret**: Optional. Leave both blank to use the bundled
        **What's Now Playing** Twitch application, which requires the web server to be on
        port 8899. Otherwise, enter the values from the application you registered above.

   4. Click "Save" to store the configuration
   5. **Important**: If you entered a Client ID, you must save the settings before proceeding to authentication
   6. Click "**Auth Wizard...**" (shown as "**Re-authenticate...**" once authenticated)
   7. Click "**Copy Broadcaster Auth URL**" to copy the authorization URL to the clipboard
   8. Paste the URL into a browser logged into your main streaming account and authorize the application
   9. You should see "Twitch OAuth2 Authentication Successful!" when complete
   10. On the next page, click "**Copy Bot Auth URL**" to authorize a separate bot account,
       or click Next to skip it

### Additional Setup Considerations

* **Bot Moderator Status**: Consider making your bot account a moderator on your channel to avoid rate limits,
  URL filters, and other restrictions.

* **Browser Authentication**: Each auth button copies a URL; nothing opens automatically. Before
  pasting the URL, make sure the browser is logged into the correct Twitch account:

  * **Copy Broadcaster Auth URL**: Log in as your **main streaming account** (the channel owner).
    This account is also used for chat if no separate bot account is authenticated.
  * **Copy Bot Auth URL**: Log in as your **bot account** (only if using a separate bot account).
    The browser shows "Twitch Chat Bot Authentication Successful!" when complete.

* **Required Permissions**: Accept the requested permissions. The broadcaster URL requests
  `chat:read`, `chat:edit`, `channel:read:redemptions`, and `channel:manage:broadcast`, for chat,
  redemptions, and stream title updates. The bot URL requests `chat:read`, `chat:edit`, and `user:bot`.

## Twitch Chat Configuration

[![Twitch Chat Settings](images/twitchbot_chat.png)](images/twitchbot_chat.png)

1. Open Settings from the **What's Now Playing** icon
2. Select **Twitch** from the **Streaming & Chat** section, then the **Chat** tab.
3. Check **Enable Twitch Chat**
4. To have the bot announce new tracks in chat, select the **Track Announce** template.

By default, the bot will respond to user commands in the form of Twitch
Replies. If you would prefer the bot just post a message, uncheck the
Replies option.

You are now ready to set permissions on user interactive commands.

### Setting Permissions

Upon launch, **What's Now Playing** will create an entry for every
`twitch/*.txt` template, built-in or in the `twitch` folder of the templates
directory. These entries will all be set to completely disabled. In
order to enable them, you will need to check the appropriate field.

Twitchbot template files added while **What's Now Playing** is running
will let anyone use them until the next run. At the next run, it will
again change them back to no permissions granted.

Once the permissions are set and Save is clicked, those permissions will
be preserved on every restart.

### Template Preview

Click the **Preview** button next to the announcement template field to open a
preview of the rendered output using sample metadata. Use the template dropdown
to browse available `twitch/*.txt` templates, then click **Use This Template**
to apply your selection back to the announcement template setting.

### Stream Title Updates

**What's Now Playing** can automatically update your Twitch stream title on
every track change using a Jinja2 template file.

1. Check **Update stream title on track change** on the Twitch **Settings** tab
2. Click **Template** to select a `twitch/*.txt` template, or use
   the default `twitch/streamtitle.txt` which renders as
   `Currently playing: Artist - Title` (artist omitted when not available)
3. Click **Preview** to open the template preview window and verify the
   output before going live
4. Click **Save**

The stream title is only sent when it changes, so repeated plays of the
same track will not trigger unnecessary API calls.

### Adding New Commands

Create a new file in the `twitch` folder of **What's Now Playing**'s `templates` directory
(`Documents/WhatsNowPlaying/templates/twitch`) called `yourcommand.txt`
where `yourcommand` is the actual command that will be executed by users
that have the appropriate template code inside it. Note that all text
will be smashed together as a single line when sent to Twitch, so be
mindful of where to put spaces.

### Built-in Commands

Post-v3.0.2, the Twitchbot will always respond to the command
'whatsnowplayingversion' . It will report the version that is running.

### Troubleshooting

* To test if the chat bot is working, you should be able to use the
  '!whatsnowplayingversion' command. **What's Now Playing** only needs
  to be running. You do not have to be live streaming to test chat.

* If the bot never connects, try getting a new OAuth token.

* Be aware that the bot may have trouble connecting if you restart
  **What's Now Playing** too quickly. It should eventually rejoin, but
  it may take several minutes.

### Additional Variables

The TwitchBot adds the following additional values for templating purposes:

| Variable | Description |
| ---- | ---- |
| cmduser | Person, bot, etc that typed the command |
| cmdtarget\[x\] | The x'th target on the command, starting with 0. For example, if the command was `!so modernmeerkat`, then `{% raw %}{{ cmdtarget[0] }}{% endraw %}` will have `modernmeerkat` in it. See below for an example. |
| startnewmessage | Split the text at this location and start a new message to send to chat. |

!!! note "Token Selection"
    The system automatically uses the most appropriate token for sending messages.
    If you have both broadcaster and chat bot tokens authenticated, chat messages
    will be sent from the bot account for cleaner presentation.

### Multiple Targets

One of the more advanced capabilities that the TwitchBot supports is a
variable number of targets. This feature allows for your users to use
one command to perform actions on, for example, multiple users.

A simple example. Given this template file:

```jinja
@{{ cmduser }} hugs @{{ cmdtarget[0] }}
```

a user typing:

``` text
modernmeerkat: !hug twitch
```

Would result in:

``` text
bot: @modernmeerkat hugs @twitch
```

But this can be expanded to do multiple users at once:

```jinja
{% raw %}
@{{ cmduser }} sends hugs to {% for people in cmdtarget %}@{{ people }} {% endfor %}
{% endraw %}
```

such that:

``` text
modernmeerkat: !hug person1 person2 person3
```

results in:

``` text
bot: @modernmeerkat sends hugs to @person1 @person2 @person3
```

### Announcing Websites

You may want to add support for announcing the website data as part of
the Twitchbot track announcement. You can pick and choose which websites
are printed by taking the following code snippet and modifying as
necessary:

```jinja { title="twitchbot_websites_snippet.txt" data-download="blob" }
{% raw %}
{% if artistwebsites %}
{% for website in artistwebsites %}
{% if 'bandcamp' in website %} |Bandcamp: {{ website }}
{% elif 'discogs' in website %} | Discogs: {{ website }}
{% elif 'facebook' in website %} | Facebook: {{ website }}
{% elif 'instagram' in website %} | IG: {{ website }}
{% elif 'last.fm' in website %} | last.fm: {{ website }}
{% elif 'musicbrainz' in website %} | MusicBrainz: {{ website }}
{% elif 'twitter' in website %} | Twitter: {{ website }}
{% elif 'wikipedia' in website %} | Wikipedia: {{ website }}
{% elif 'youtube' in website %} | YouTube: {{ website }}
{% elif 'wikidata' in website %}
{% else %} | Official homepage: {{ website }}
{% endif %}
{% endfor %}
{% endif %}
{% endraw %}
```
