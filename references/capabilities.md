# Capability matrix

| Area | Operation | Status | Requires |
|------|-----------|--------|----------|
| image | resize, crop, rotate, compress, adjust, convert, watermark, overlay, combine, filter, transparent_png | supported | Pillow |
| image | remove_bg | experimental | rembg |
| video | trim, split, merge, speed, audio_extract, aspect, compress, thumbnail, text, subtitle, music, effect | supported | ffmpeg |
| video | transition | experimental | ffmpeg xfade |
| audio | trim, merge, denoise, normalize, fade, speed, pitch, convert, waveform | supported | ffmpeg |
| audio | transcribe | experimental | whisper |
| document | create, replace, headings, paragraphs, tables, images, styles, report | supported | python-docx |
| document | to_pdf | experimental | pandoc |
| pdf | merge, split, extract_pages, rearrange, rotate, watermark, annotate, extract_text, extract_images, compress | supported | PyMuPDF |
| pdf | fill_form | supported* | pypdf (*AcroForm only) |
| spreadsheet | create, write_cells, formula, format, table, chart, clean, import_csv, export_csv | supported | openpyxl/pandas |
| presentation | create, add/remove slide, set_text, image, shape, table, chart, theme | supported | python-pptx |
| code | read, write, patch, search_replace, refactor_rename, syntax_check, diff, format, backup | supported | stdlib (+ optional formatters) |

\* PDF form fill quality depends on the source form.
