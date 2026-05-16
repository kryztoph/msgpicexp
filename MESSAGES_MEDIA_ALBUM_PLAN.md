# Apple Messages Media Album Plan

## Goal

Create an Apple Photos album containing photos and videos that came from Apple Messages.

## Scope

Use locally available Messages attachments from:

```text
~/Library/Messages/Attachments
```

This only includes attachments currently downloaded on the Mac. Older Messages in iCloud attachments may need to be opened or downloaded in Messages first.

## Media Types

Include images:

```text
.jpg .jpeg .png .heic .gif .tiff .webp
```

Include videos:

```text
.mov .mp4 .m4v .avi .hevc
```

## Plan

1. Create a staging folder:

   ```text
   ~/Pictures/Messages Media Import
   ```

2. Recursively scan `~/Library/Messages/Attachments`.

3. Filter files by supported image and video extensions.

4. Copy matching files into the staging folder.

5. Deduplicate by file hash, not filename.

6. Create or reuse an Apple Photos album:

   ```text
   Messages Media
   ```

7. Import the staged media into that album.

8. Log skipped or failed imports for review.

9. Verify the result:
   - Album exists in Apple Photos.
   - Photos imported correctly.
   - Videos play in Photos.
   - GIF behavior is acceptable.
   - Album count roughly matches staged media count.

## Permissions

The import script or automation will likely need:

- Full Disk Access to read `~/Library/Messages`
- Photos access to import into Apple Photos

## Notes

Apple Photos generally handles `.mov`, `.mp4`, `.m4v`, HEIC, JPEG, PNG, and GIF well. Some `.avi` files or unusual codecs may fail and may need conversion before import.

The safest implementation is a repeatable local script that scans attachments, stages only new unique files, and imports them into the same Photos album.
