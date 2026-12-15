# Video module

Requires system **FFmpeg** + **FFprobe** (`brew install ffmpeg`).

## Operations

| Op | CLI | Notes |
|----|-----|-------|
| trim | `paramedit video trim FILE --start 5 --end 20` | timestamp-based |
| merge | `paramedit video merge a.mp4 b.mp4` | concat demuxer |
| speed | `paramedit video speed FILE --factor 1.5` | video+audio |
| aspect | `paramedit video aspect FILE --preset shorts` | youtube/instagram/shorts/tiktok/reels |
| compress | `paramedit video compress FILE --crf 28` | libx264 |
| thumbnail | `paramedit video thumbnail FILE --at 00:00:01` | JPG frame |
| extract-audio | `paramedit video extract-audio FILE` | |

Experimental via engine/MCP: transitions, text overlay, subtitles, music, effects.
Optimized for CPU; no GPU required.
