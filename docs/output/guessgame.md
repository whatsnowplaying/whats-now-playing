# Guess Game

**What's Now Playing** includes an interactive hangman-style game that runs in your Twitch chat, allowing
viewers to guess the currently playing track and artist. Players earn points for correct guesses, with a
leaderboard system to track top performers across your stream session and all-time.

## What It Provides

* **Interactive Chat Game**: Viewers type commands like `!guess e` or `!guess house` to play
* **Automatic Announcements**: Bot announces new games in chat when tracks change
* **Real-time OBS Display**: Shows masked track/artist names and game state in your stream overlay
* **Online Game Board**: Optional web display at whatsnowplaying.com with Charts API integration
* **Leaderboard System**: Tracks both session and all-time scores with configurable size
* **Flexible Solve Modes**: Configure whether viewers must guess track, artist, or both
* **Smart Scoring**: Points awarded based on letter frequency (rare letters = more points)
* **Automatic Games**: New games start when your track changes and end after a configurable duration
* **User Statistics**: Players can check their stats with a customizable command (default: `!mypoints`)

## Setup

### Prerequisites

Before enabling the Guess Game, you must have:

1. **Twitch Bot configured**: See [TwitchBot](twitchbot.md) for authentication setup
2. **Webserver enabled**: See [Webserver](webserver.md) for configuration

### Enable the Chat Commands

The Guess Game adds two chat command templates (`twitchbot_guess.txt` and `twitchbot_mypoints.txt`)
that are **disabled by default**. You must enable them in the Twitch Chat settings:

1. Open Settings from the **What's Now Playing** menu/tray icon
2. Select **Twitch** from the **Streaming & Chat** section, then the **Chat** tab
3. Find the `guess` and `mypoints` entries in the permissions list and check the appropriate
   permission levels (e.g. Anyone)
4. Click Save

See [TwitchBot → Setting Permissions](twitchbot.md#setting-permissions) for details.

### Enabling the Guess Game

> NOTE: The **Guess Game** menu item is only available when Twitch Bot
> is fully configured (access token and channel set). If it appears grayed out,
> complete the [TwitchBot setup](twitchbot.md) and save settings first.

**macOS:**

1. Click the **What's Now Playing** menu bar icon
2. Check **Guess Game**

**Windows:**

1. Right-click the **What's Now Playing** system tray icon
2. Check **Guess Game**

**Linux:**

1. Click the **What's Now Playing** system tray icon
2. Check **Guess Game**

### Configuration

1. Open Settings from the **What's Now Playing** menu/tray icon
2. Select **Guessgame** from the **Streaming & Chat** section
3. Configure the settings on each tab:

#### Basic Settings Tab

[![Guess Game Basic Settings](images/guessgame_basic.png)](images/guessgame_basic.png)

| Setting | Description | Default |
| ------- | ----------- | ------- |
| Guess Command | Chat command viewers use to submit guesses | `guess` |
| Stats Command | Chat command viewers use to check their statistics | `mypoints` |
| Game Duration | Maximum time in seconds before game times out | `120` (2 minutes) |
| Leaderboard Size | Number of top players shown on leaderboard | `10` |
| First Solver Bonus Threshold | Difficulty threshold (0.0-1.0) for awarding first solver bonus | `0.70` |
| Solve Mode | How the game determines completion (see below) | Separate Solves |

**Solve Modes:**

* **Separate Solves**: Track and artist are independent objectives (players can solve one without the other)
* **Either**: Exact match of track OR artist wins the entire game
* **Both Required**: Players must guess both track AND artist together to win

#### Advanced Tab

[![Guess Game Advanced Settings](images/guessgame_advanced.png)](images/guessgame_advanced.png)

**Scoring Configuration:**

| Setting | Description | Default |
| ------- | ----------- | ------- |
| Common Letter Points | Points for guessing common letters (e, a, i, o, etc.) | `1` |
| Uncommon Letter Points | Points for guessing uncommon letters (d, h, l, etc.) | `2` |
| Rare Letter Points | Points for guessing rare letters (q, x, z, j) | `3` |
| Correct Word Points | Points for guessing a correct word in track/artist | `10` |
| Wrong Word Penalty | Penalty for guessing an incorrect word | `-1` |
| Complete Solve Points | Bonus for completely solving track or artist | `100` |
| First Solver Bonus | Additional bonus for being first to solve (on difficult tracks) | `50` |

**Leaderboard Management:**

* **Clear All Leaderboards** button: Permanently deletes all user scores (session and all-time)
* **Remove User from All-Time Leaderboard**: Enter a Twitch username and click **Remove from All-Time**
* **Excluded from scoring**: Comma-separated usernames who can still guess but earn no further points;
  their existing scores stay on the leaderboards until removed or cleared

**Advanced Options:**

| Setting | Description | Default |
| ------- | ----------- | ------- |
| Auto Reveal Common Words | Automatically reveal very common words (the, and, of, etc.) | Disabled |
| Time Bonus Enabled | Award bonus points for solving quickly | Disabled |
| Send game state to charts server (for live display on profile) | Enable online game board at whatsnowplaying.com (requires Charts API key) | Enabled |
| Grace Period | Seconds after game ends to still accept guesses (accounts for Twitch stream delay) | 5 |

## OBS Integration

The easiest way to add Guess Game sources to OBS is via **Export for OBS** in the system tray
menu; it creates a scene collection with all three sources pre-configured. See
[Export for OBS](obs-export.md) for details.

To add sources manually, use the URLs below.

The Guess Game provides two sets of OBS browser sources. The WebGL versions use animated
effects and require OBS Studio's built-in browser (CEF), which supports WebGL. The basic
versions work everywhere.

### Game Display

[![Active guess game display](images/guessgame_template.png)](images/guessgame_template.png)

[![Failed guess game display](images/guessgame_failed.png)](images/guessgame_failed.png)

Shows the current game state with masked track and artist names, time remaining, guessed letters,
and game status (Active, Solved, Timeout, Waiting).

* **WebGL** (animated tiles, particle effects, shader background):
  `http://localhost:8899/guessgame/guessgame-webgl.htm` — dimensions: `800x500`
* **Basic** (standard HTML/CSS):
  `http://localhost:8899/guessgame/guessgame.htm` — dimensions: `640x600`

### Leaderboard Display

[![All-time leaderboard display](images/guessgame_leaderboard.png)](images/guessgame_leaderboard.png)

Shows rank, username, total score, and number of solves with gold/silver/bronze styling for the
top 3. The URL `?type=` parameter controls which data is displayed.

#### Session Leaderboard

* **WebGL**: `http://localhost:8899/guessgame/guessgame-leaderboard-webgl.htm?type=session`
* **Basic**: `http://localhost:8899/guessgame/guessgame-leaderboard.htm?type=session`
* Dimensions: `550x700`

#### All-Time Leaderboard

* **WebGL**: `http://localhost:8899/guessgame/guessgame-leaderboard-webgl.htm?type=all_time`
* **Basic**: `http://localhost:8899/guessgame/guessgame-leaderboard.htm?type=all_time`
* Dimensions: `550x700`

## How It Works

### Game Flow

1. **Track Changes**: When a new track starts playing, the Guess Game automatically begins
2. **Chat Announcement**: An automatic announcement is sent to Twitch chat when the game starts
3. **Chat Commands**: Viewers type `!guess <letter or word>` in Twitch chat
4. **Guess Processing**:
    * **Single letters**: Revealed if present in track/artist, points awarded by frequency
    * **Words**: Checked against track/artist name, bonus points if correct
    * **Complete matches**: If track/artist fully matches, that objective is solved
5. **Game Ends**: When solved or time expires, game ends and scores are saved
6. **Next Track**: Process repeats for the next song

### Guess Normalization

The game intelligently handles variations in guesses:

* **Case insensitive**: `HOUSE`, `house`, and `House` are all equivalent
* **Ampersand variants**: `&`, `and`, and `n` are treated as interchangeable
* **Punctuation**: Periods in artist names (e.g., `N.W.A` vs `NWA`) are handled

### Grace Period for Stream Delay

Viewers watching your Twitch stream experience a delay (typically 5-15+ seconds), meaning they're hearing tracks
behind real-time. To ensure fair gameplay, the Guess Game includes a configurable **Grace Period**:

* **After a game ends** (solved, timeout, or track change), guesses are still accepted for the configured grace
  period (default: 5 seconds)
* **Viewers see the ended game** with revealed answers, but their "late" guesses from stream delay are still
  processed and scored
* **Leaderboards reflect reality**: Scores account for what viewers actually experienced on their delayed streams
* **Configurable**: Adjust the grace period (0-60 seconds) in Streaming & Chat → Guessgame → Advanced to match your
  stream's typical delay

This ensures viewers on delayed streams aren't penalized and get credit for guesses they made while the game was
still active on their screen.

### Scoring System

Points are awarded based on guess type and letter frequency:

* **Common letters** (e, a, i, o, t, u, s, n, r): 1 point each
* **Uncommon letters** (all other letters, e.g. d, h, l, c, m): 2 points each
* **Rare letters** (q, x, z, j): 3 points each
* **Correct words**: 10 points
* **Wrong words**: -1 point (penalty)
* **Complete solve**: 100 point bonus
* **First solver bonus**: 50 additional points (on difficult tracks with threshold above configured value)

## Online Game Board

If you have a **Charts API key** configured and have enabled
**Send game state to charts server (for live display on profile)** in the Guess Game settings,
an online copy of your game board is available at:

```text
https://whatsnowplaying.com/guessgame/(your-twitch-username)
```

This web-based display shows:

* Current masked track and artist
* Time remaining
* Live leaderboards (session and all-time)
* Game status updates in real-time

**Benefits:**

* **Share with viewers**: Post the link in your chat for viewers who want a dedicated game view
* **Mobile-friendly**: Viewers on mobile devices can follow along without watching the stream
* **No OBS required**: Provides game display even if you don't use OBS overlays
* **Always synchronized**: Updates every 2 seconds during active games

**Requirements:**

1. **Charts Account**: Sign up at <https://whatsnowplaying.com> and obtain an API key
2. **Configure API Key**: Add your Charts API key in Output & Display → Charts
3. **Enable Sync**: Ensure "Send game state to charts server (for live display on profile)" is enabled in
   Streaming & Chat → Guessgame

### Difficulty Calculation

The game calculates difficulty based on:

* Total number of unique letters in track and artist
* Length of track and artist names
* Tracks with difficulty above the configured threshold award first solver bonus

## Templates

The Guess Game uses Jinja2 templates for chat responses and OBS display:

### Chat Templates

**twitchbot_guess.txt**: Response when a viewer makes a guess

```jinja { title="twitchbot_guess.txt" data-download="blob" }
{% raw %}
{% if guess_error -%}
{{ guess_error }}
{%- elif guess_already_guessed -%}
@{{ guess_user }} "{{ guess_text }}" is already revealed!
{%- elif guess_already_solved -%}
@{{ guess_user }} That part is already solved!
{%- elif guess_solved and guess_solve_type == "both" -%}
@{{ guess_user }} 🎉 GAME COMPLETE! +{{ guess_points }} points! The answer was: {{ guess_masked_track }} by {{ guess_masked_artist }}
{%- elif guess_solve_type == "track" -%}
@{{ guess_user }} 🎵 TRACK SOLVED! +{{ guess_points }} points! Now guess the artist: {{ guess_masked_artist }}
{%- elif guess_solve_type == "artist" -%}
@{{ guess_user }} 🎤 ARTIST SOLVED! +{{ guess_points }} points! Now guess the track: {{ guess_masked_track }}
{%- elif guess_correct -%}
@{{ guess_user }} ✓ Correct! +{{ guess_points }} points | Track: {{ guess_masked_track }} | Artist: {{ guess_masked_artist }}
{%- else -%}
@{{ guess_user }} ✗ Not quite! | Track: {{ guess_masked_track }} | Artist: {{ guess_masked_artist }}
{%- endif -%}
{% endraw %}
```

**twitchbot_mypoints.txt**: Response when a viewer checks their stats

```jinja { title="twitchbot_mypoints.txt" data-download="blob" }
{% raw %}
{% if stats_none -%}
@{{ stats_user }} You haven't played yet! Type !guess to start playing.
{%- else -%}
@{{ stats_user }} Session: {{ stats_session_score }} pts ({{ stats_session_solves }} solves,
{{ stats_session_guesses }} guesses) | All-Time: {{ stats_all_time_score }} pts
({{ stats_all_time_solves }} solves)
{%- endif -%}
{% endraw %}
```

**twitchbot_gamestart.txt**: Automatic announcement when a new game starts

```jinja { title="twitchbot_gamestart.txt" data-download="blob" }
{% raw %}
🎮 New guessing game! Type !{{ guess_command }} <letter or word> to play | Track: {{ masked_track }} |
Artist: {{ masked_artist }}
{% endraw %}
```

### Template Variables

#### twitchbot_guess.txt variables

| Variable | Description |
| -------- | ----------- |
| `guess_user` | Twitch username who made the guess |
| `guess_text` | The text the viewer submitted |
| `guess_correct` | Boolean: true if the guess was correct |
| `guess_points` | Points awarded/deducted for this guess |
| `guess_masked_track` | Track name with unguessed letters as underscores |
| `guess_masked_artist` | Artist name with unguessed letters as underscores |
| `guess_solved` | Boolean: true if the game is now completely solved |
| `guess_solve_type` | Which part was just solved: `"track"`, `"artist"`, or `"both"` (only set on a solve) |
| `guess_track_solved` | Boolean: true if the track portion is solved |
| `guess_artist_solved` | Boolean: true if the artist portion is solved |
| `guess_already_guessed` | Boolean: true if this letter/word was already guessed |
| `guess_already_solved` | Boolean: true if this part of the game is already solved |
| `guess_error` | Error message string (e.g. no active game); only set on errors |

#### twitchbot_mypoints.txt variables

| Variable | Description |
| -------- | ----------- |
| `stats_user` | Twitch username who requested stats |
| `stats_none` | Boolean: true if the user has never played |
| `stats_session_score` | User's points in the current session |
| `stats_session_solves` | User's solve count in the current session |
| `stats_session_guesses` | User's guess count in the current session |
| `stats_all_time_score` | User's all-time point total |
| `stats_all_time_solves` | User's all-time solve count |
| `stats_all_time_guesses` | User's all-time guess count |

#### twitchbot_gamestart.txt variables

| Variable | Description |
| -------- | ----------- |
| `guess_command` | Configured guess command (default: `guess`) |
| `masked_track` | Track name with all letters hidden as underscores |
| `masked_artist` | Artist name with all letters hidden as underscores |
| `time_limit` | Maximum game duration in seconds |

## Troubleshooting

### Game Not Starting

* Verify Twitch bot is connected (test with `!whatsnowplayingversion`)
* Check that Guess Game is enabled in the menu/tray icon
* Ensure a track is actually playing (game starts on track changes)

### Chat Commands Not Working

* **Enable the commands**: In Settings → Twitch → Chat, the `guess` and `mypoints` commands must be
  explicitly enabled (they are disabled by default)
* Check that template files exist: `twitchbot_guess.txt` and `twitchbot_mypoints.txt`
* Verify bot has proper OAuth authentication

### OBS Display Not Updating

* Confirm webserver is enabled and running on correct port
* Check browser source URL matches your webserver port
* Try refreshing the browser source in OBS

### Scores Not Saving

* Check logs for database errors
* Verify write permissions in **What's Now Playing** cache directory
* Try clearing leaderboards and restarting

## Tips for Stream Engagement

### Getting Started

* **Test offline first**: Run through several tracks before going live to verify setup and timing
* **Explain clearly**: When you first enable it, take 30 seconds to explain the rules to your chat
* **Start simple**: Use "Separate Solves" mode initially - easier for new players to understand
* **Make it visible**: Position the OBS overlay prominently so viewers notice when games start

### Building Participation

* **Call out new games**: Even though auto-announcements happen, verbally mention "new game starting!"
  when you notice tracks changing
* **Celebrate solvers**: Give shout-outs when someone solves a track - viewers love recognition
* **Give hints**: If a game is going unsolved, drop subtle hints ("This artist is from Detroit...")
* **Welcome newcomers**: When someone plays for the first time, acknowledge them and explain briefly

### Leaderboard Strategies

* **Show it between sets**: Display the leaderboard overlay during breaks or between mixing sessions
* **Weekly/monthly resets**: Clear session scores regularly to give everyone fresh chances to compete
* **Call out the leaders**: Mention top 3 players periodically to create friendly competition
* **Track all-time legends**: Keep all-time leaderboards running for long-term community engagement

### Incentives and Rewards

* **Channel points**: Award bonus points to top session performers
* **Discord roles**: Give leaderboard leaders special roles in your community Discord
* **Shout-outs**: Feature top players in social media posts or stream recaps
* **Track requests**: Let weekly winners pick a track for your next stream
* **Merchandise**: Run monthly contests with prizes for cumulative top scores

### Difficulty and Balance

* **Adjust timeout duration**: Shorter durations (60-90s) create urgency; longer (3-5 min) allow
  casual participation
* **Consider your music**: Obscure tracks are harder but more rewarding to solve
* **Match your audience**: Electronic music fans might struggle with mainstream pop (and vice versa)
* **Use "Either" mode**: For very difficult tracks, allow solving just track OR artist to maintain momentum
* **Auto-reveal common words**: Enable this setting if your track titles have many filler words
  (the, and, of, etc.)

### Technical Tips

* **OBS layout**: Place game display near your track info - viewers naturally look there
* **Font sizing**: Make masked text large enough to read on mobile devices (many viewers watch on phones)
* **Leaderboard placement**: Side panels or overlays during transitions work well
* **Test on mobile**: Check how your overlays look on smaller screens

### Advanced Engagement

* **Themed streams**: "Guess the 90s house track" nights with appropriate difficulty settings
* **Team competitions**: Track scores manually for "regulars vs newcomers" friendly rivalries
* **Streak tracking**: Manually recognize players who solve multiple games in a row
* **Custom announcements**: Edit `twitchbot_gamestart.txt` to match your stream's personality
* **Integration**: Mention game stats in your post-stream recaps or YouTube highlights

### Common Pitfalls to Avoid

* **Don't make it mandatory**: Let viewers choose to participate - forced engagement backfires
* **Avoid extreme difficulty**: If nobody solves games for 30+ minutes, decrease timeout or change mode
* **Don't ignore participants**: Always acknowledge guesses and solvers, even if you're focused on mixing
* **Balance attention**: Keep focus on your music - the game enhances your stream, it shouldn't dominate it
