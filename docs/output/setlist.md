# Real-time Setlist

Real-time Setlist appends each track to a file as it plays, using a template, so the setlist
is always up to date during a session.

## Setup

[![Real-time Setlist settings](images/setlist.png)](images/setlist.png)

1. Open Settings from the **What's Now Playing** icon
2. Select **Output & Display → Real-time Setlist**
3. Check **Enable Real-time Setlist**
4. Choose a **Template File** (it starts empty) and check the **File Pattern**. Both are
   required when Enable is checked. See below.
5. Click **Save**

## Settings

* **Template File** - The [Jinja2
  template](https://jinja.palletsprojects.com/en/stable/templates/) used to write each
  entry. **Browse for File ...** opens the template chooser, which lists the `setlist-*.txt`
  templates in the `plain` folder, such as `plain/setlist-table.txt`, `plain/setlist-csv.txt`,
  and `plain/setlist-timestamp.txt`. See
  [Templates](../reference/templatevariables.md) for more information.
* **File Pattern** - The file name, using
  [strftime](https://docs.python.org/3/library/time.html#time.strftime) codes for the date
  and time. The default is `setlist-%Y%m%d-%H%M%S.txt`.

Files are written to the `Documents/WhatsNowPlaying/setlists` directory. If the template
output does not end with a newline, one is added after each entry.
