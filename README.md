# atv-epg

Guías de TV (XMLTV de [epgshare01](https://epgshare01.online/)) partidas en un archivo chiquito por canal para **ATV+**.
Una tarea de GitHub Actions corre una vez al día y publica el resultado con GitHub Pages:

- `index.json` — todos los canales: `{"id", "n" (nombre), "f" (archivo de origen), "h"}`
- `c/<h>.json` — programación de un canal (`h` = primeros 16 caracteres del SHA-1 de su id): `{"p": [[inicio_ms, fin_ms, título, descripción], …]}`

No contiene listas, fuentes ni datos de nadie: solo la programación pública de epgshare01.
