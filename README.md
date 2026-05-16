# Messages Media Album

Local tool for collecting photos and videos from Apple Messages attachments and importing them into an Apple Photos album.

## What It Does

- Scans `~/Library/Messages/Attachments`
- Finds common image and video files
- Copies unique files into `~/Pictures/Messages Media Import`
- Deduplicates by SHA-256 hash
- Optionally imports the staged files into an Apple Photos album named `Messages Media`

## Usage

Stage media only:

```sh
python3 messages_media_album.py
```

Stage and import into Apple Photos:

```sh
python3 messages_media_album.py --import-to-photos
```

Test on a small sample:

```sh
python3 messages_media_album.py --limit 25
```

Use a custom album name:

```sh
python3 messages_media_album.py --album "Messages Photos and Videos" --import-to-photos
```

Rebuild the staging manifest from existing staged files:

```sh
python3 messages_media_album.py --rescan-existing
```

## Permissions

macOS may require permissions before the tool can read Messages attachments or import into Photos.

Grant your terminal app Full Disk Access:

```text
System Settings > Privacy & Security > Full Disk Access
```

When importing, macOS may also ask for permission to control Photos.

## Notes

The tool only sees attachments downloaded to this Mac. If Messages in iCloud has older attachments that are not local, open or download them in Messages first.

Some uncommon video containers or codecs may not import into Photos. Failed import batches are logged to:

```text
~/Pictures/Messages Media Import/failed_imports.txt
```
