---
name: media-convert
description: Convert a bounded local media clip and verify playback and duration.
metadata:
  version: "1.0.0"
---

Required tools — `ffmpeg`, `ffprobe`, `imagemagick`.

Use only granted inputs in /workspace/input. Work in /workspace/project and /workspace/tmp. If a required tool is unavailable, report the gap without installing packages.

1. Inspect allowed local inputs with ffprobe -v error -show_streams -show_format. Reject playlists, remote protocols, excessive duration, frame size or stream counts. Set a deadline and cap output size.
2. Encode to a unique temporary file with ffmpeg -nostdin -protocol_whitelist file -i input.mp4 -map 0:v:0 -map 0:a? -map_metadata -1 -c:v libvpx-vp9 -c:a libopus draft.webm. Preserve aspect ratio. Terminate the process and remove drafts on cancellation or timeout.
3. Verify expected streams, codecs and duration with ffprobe. Decode through ffmpeg -v error -xerror -i draft.webm -f null - and inspect representative frames. Use ImageMagick for requested raster thumbnails. Publish only after the complete decode succeeds.

Move only verified regular files into /workspace/output. Record names, sizes and SHA-256 digests. Keep drafts private.
