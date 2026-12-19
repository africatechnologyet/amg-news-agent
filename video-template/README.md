# AMG Video Template

One engine, many videos. Each video = one story file in `stories/`.

Render: `python3 render.py stories/<name>.json` → `out/<name>.mp4` (1080x1920, 30 fps)
Check frames first: `python3 render.py stories/<name>.json --stills 1,5,9`

## Scene parts (mix any per scene)
| key | what it draws |
|---|---|
| `hook: true` + `title`, `kicker` | big opening headline |
| `tag` | section name in the top bar (progress dashes follow tags) |
| `title` | headline; wrap words in `[[ ]]` for the red block |
| `camera: {lon, lat, zoom, spin}` | where the globe flies to (zoom 1 = whole globe) |
| `highlight: ["Ethiopia", ...]` | countries lit red (Natural Earth names) |
| `pin: {lon, lat, label, sub, flag}` | city pin + flag (ET, KE, EG, AE, DJ, ER, SD, SO) |
| `labels: ["Tigray", ...]` | region names (Amharic + English) |
| `stat: {from, to, suffix, label, barMax}` | counting number + bar |
| `card: {src, caption, credit}` | photo or video clip card (`media/…jpg` or `.mp4`) |
| `chips: ["…"]` | red tags |
| `arcs: {from, to: [{lon, lat, label}]}` | animated lines between places |
| `end: {…}` | AMG end card |
| `say` | narration text → subtitles, 2 words at a time |
| `subtitles: false` | no subtitles (outro) |
| `audio` | narration file for this scene; scene length follows it |
| `duration` | seconds (used when there is no `audio`) |

Story level: `music` (bed under everything), `subtitleY` (subtitle height).

Regions: OCHA/HDX Ethiopia admin-1 (14 regions, valid from 2025-01-01, updated 18 Dec 2026). Story option `contested`: defaults to "Tigray" (AMG choice); "separate" or another region name also work.
