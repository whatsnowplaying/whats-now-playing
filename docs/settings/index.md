# General

[![General Settings](images/general.png)](images/general.png)

* **Notification Indicator** - Selecting this option will show a system
  notification when new track info is detected.

  * This is useful for verifying that the app is polling and
    retrieving data.
  * The notification displays the track information after detection.
  * Some software (such as Serato) will not show notifications in
    full-screen mode. You may need to take it out of full screen mode
    to see the notification.

* **Write Delay** - The amount of time, in seconds, to delay writing the
  new track info once it's retrieved. The default is 10 seconds; a blank
  field is treated as 0.

  A setting of zero will update the track info on-screen immediately
  as a new track is detected. If you're blending or crossfading, this
  may be too soon; viewers would see the new track title before they
  can hear it. A delay of 5–10 seconds gives your mix time to settle
  before the display updates. Artist Extras also uses this window to
  download images, so a longer delay means more content is ready when
  the track appears.

* **Recognition & Replacement** - By default, lookups (the file's own
  tags, Music Recognition services, and MusicBrainz) only fill in missing
  information. **Track title** and **Artist** let those lookups replace
  the title and artist that were already there. If the file's tags
  include artist websites, only those are used unless **Artist Websites**
  is selected, which adds the websites found by lookups and Artist
  Extras.

* **Runtime Logging** - By default, **What's Now Playing** will write
  debug logs into your `Documents/WhatsNowPlaying/logs` directory. This option
  lets you control the level of logging.

* **Tray Icon** - Controls whether the tray icon uses a light or dark variant.

  * **Auto** (default) — switches automatically based on the OS color scheme.
  * **Light** — always use the light (black) icon regardless of OS theme.
  * **Dark** — always use the dark (white) icon regardless of OS theme.

  Use Light or Dark to override Auto if your OS theme reporting is unreliable
  (e.g. macOS with wallpaper tinting enabled).

* **Certificate Trust** - Controls which certificate authorities are used to
  verify the sites **What's Now Playing** connects to. A computer that has not
  been updated in several years may no longer recognise the authorities that
  MusicBrainz, Discogs, and the other services use, which shows up as missing
  artwork and biographies rather than as an obvious error.

  * **Automatic** (default) — checks once whether this computer's certificates
    still work and quietly switches to the bundled set if they do not.
  * **Operating system** — always use this computer's certificates. Required if
    your network inspects traffic with a certificate your workplace installed.
  * **Bundled with What's Now Playing** — always use the bundled certificates.

  Changes take effect the next time **What's Now Playing** starts.

* **Update Track** - By default, the update check only offers stable
  releases. Select **Include pre-release versions when checking for
  updates** to be offered preview builds as well. If you are already
  running a preview build, you are offered newer previews regardless of
  this setting. The check runs when **What's Now Playing** starts, so a
  change applies from the next start.

* **Configuration Backup** - Export and import your complete
  configuration to make version upgrades easier.

  * **Export Configuration** - Saves all your settings to a JSON file.
    This includes API keys, passwords, file paths, and all plugin
    configurations. ⚠️ **Security Warning**: The exported file
    contains sensitive data including API keys and passwords. Store it
    securely and do not share it.
  * **Import Configuration** - Restores settings from a previously
    exported JSON file. This will overwrite your current settings.
    Cache and runtime settings are automatically excluded and rebuilt.
    File paths whose folder does not exist on the current machine are skipped
    automatically; a warnings file named after the imported file (for
    example `settings_import_warnings.txt` for `settings.json`) is generated
    next to it, listing any paths that need to be reconfigured manually.
  * **Portability**: The exporting machine's home directory is recorded in
    the file so paths are automatically remapped when importing on a different
    machine or operating system.
  * **Use Cases**:
    * Back up settings before major version upgrades
    * Transfer settings between installations
    * Restore settings after a fresh install
    * Recover from configuration corruption

At the bottom of every page will be the "Reset", "Cancel", and "Save"
buttons:

* **Reset** - Change all settings back to default
* **Cancel** - Close the window without saving
* **Save** - Save the settings
