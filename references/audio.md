# Audio module

Requires **FFmpeg**. Optional transcription: `pip install 'paramedit[audio-ai]'` (Whisper `tiny` recommended on 8 GB RAM).

## Operations

| Op | CLI |
|----|-----|
| trim | `paramedit audio trim FILE --start 0 --end 10` |
| merge | `paramedit audio merge a.wav b.wav` |
| denoise | `paramedit audio denoise FILE` |
| normalize | `paramedit audio normalize FILE` |
| fade | `paramedit audio fade FILE --in 1 --out 1` |
| convert | `paramedit audio convert FILE --format mp3` |
| waveform | `paramedit audio waveform FILE` |

Engine/MCP also: `speed`, `pitch`, `transcribe` (experimental, local Whisper only).
