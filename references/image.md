# Image module

Requires: `pip install 'paramedit[image]'`  
Optional: `paramedit[image-cv]`, `paramedit[image-ai]` (rembg)

## Operations

| Op | CLI | Key args |
|----|-----|----------|
| resize | `paramedit image resize FILE --width N --height N` | width/height |
| crop | `paramedit image crop FILE --left --top --right --bottom` | box |
| rotate | `paramedit image rotate FILE --degrees 90` | degrees |
| compress | `paramedit image compress FILE --quality 75` | quality |
| adjust | `paramedit image adjust FILE --brightness 1.2` | brightness/contrast/saturation/sharpness |
| convert | `paramedit image convert FILE --format png` | format |
| watermark | `paramedit image watermark FILE --text "..."` | text |
| filter | `paramedit image filter FILE --name grayscale` | grayscale/blur/sharpen/edge/contour |
| combine | `paramedit image combine a.png b.png --direction horizontal` | direction |
| remove-bg | `paramedit image remove-bg FILE` | experimental (rembg) |

Default output: `*_edited` sidecar (non-destructive).
