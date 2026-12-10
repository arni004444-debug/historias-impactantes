# Historias Impactantes: manual de producción automática

Canal de historias interactivas de misterio/terror en español ("elige tu camino"). Cada vídeo es una
parte de una historia; acaba con dos opciones A y B, la audiencia vota y la opción ganadora decide la
parte siguiente. Se publican **2 vídeos al día**: **14:00** y **21:30** (hora de España).

Cuentas: Instagram `histo_riasimpactantes`, TikTok `@Arni0044_` (nombre: histo_riasimpactantes),
YouTube `histo_riasaltas`. Publicación a través del conector **Windsor.ai for Social Media**.

## 0. Preparar el entorno
1. Clona este repositorio y ejecuta `bash engine/setup.sh` (instala la voz Kokoro, OpenCV, etc.).
2. Lee `state.json`.

## 1. Decidir qué toca
`state.json` guarda la historia en curso, la última parte publicada, los IDs de cada publicación
y los IDs de los comentarios A/B de Instagram.

**Si hay una historia en curso y la última parte no era el final**: cuenta los votos de la última parte.
- Instagram: `get_data` (connector `instagram`, campos `comment_id, comment_text, comment_like_count, media_id`,
  rango `last_3dT`), filtra por el `media_id` guardado.
- YouTube: `get_data` (connector `youtube`, campos `comment_id, comment_text, comment_like_count, video`), filtra por el vídeo.
- TikTok: `get_data` (connector `tiktok_organic`, campos `comment_id, comment_text, comment_likes, comment_video_id`).
- Pasa las filas a `python3 engine/votes.py rows.json`. Si hay empate o 0 votos, elige la opción más
  interesante para la historia. Guarda el resultado en `state.json`.
- Escribe la parte siguiente siguiendo la opción ganadora. Una historia dura entre **3 y 5 partes**;
  la última lleva `"final": true` (sin opciones A/B) y termina con un giro potente.

**Si no hay historia en curso (o la anterior terminó)**: investiga tendencias ANTES de inventar la nueva.
- Busca en la web qué historias de misterio/terror, casos reales, leyendas urbanas o noticias inquietantes
  están en tendencia hoy (TikTok, YouTube Shorts, Reels, noticias en español).
- Fórmulas que funcionan en este formato (cuentas como @historiasalfilo): situaciones cotidianas que se
  vuelven inquietantes (un mensaje de "mamá" que no es ella, un viaje en Cabify, una cena familiar, un examen,
  una herencia, un décimo de lotería) y casos reales con fecha y lugar (la granja de Hinterkaifeck — Baviera 1922,
  el paso Diátlov — Urales 1959, el faro de las islas Flannan — 1900).
- Alterna: caso real histórico ↔ situación cotidiana moderna. No repitas historias ya hechas (mira `stories/`).

## 2. Escribir el guion (`stories/<id>/pN/story.json`)
- Segunda persona ("Eres…", "Abres la puerta…"), frases cortas, gancho en los primeros 3 segundos.
- 9–12 escenas, ~200–230 palabras de narración (≈ 85–100 s de vídeo).
- Voces (Kokoro, español): narrador `em_alex`; otro hombre `em_santa`; mujer (la madre, etc.) `ef_dora`.
  Los diálogos de personajes van en `lines` con su voz.
- La última escena es `"image": "END"`: "¿Qué haces? La A: … O la B: … Sígueme para ver la parte N+1."
  (en el final: cierra la historia y "Sígueme para la próxima historia").
- Mensajes de móvil: usa el campo `phone` (ver `engine/render.py`), queda como en el vídeo de referencia.
- Formato completo de campos en la cabecera de `engine/render.py`.

## 3. Ilustraciones (estilo OBLIGATORIO)
Genera con Figma `generate_image`, **modelo `gemini-3.1-flash-image`**, width 1152 × height 2048, en el
archivo Figma `aJ4oNwFqoO9xMG9szKrLCB` (crea sesión con `create_session` primero). Empieza SIEMPRE el prompt con:

> Simple stylized 3D render like an indie game cutscene made in Blender: smooth untextured matte materials,
> simplified low-detail models with clean bevelled shapes, characters with simple smooth faces and minimal
> features, soft cinematic lighting, moody atmosphere (not photorealistic, not a comic, no outlines).

y después la escena + paleta + "Vertical 9:16, no text."

- Los créditos de Figma IA dan ~25 imágenes al día (se reinician a las 01:00). Usa **como máximo 9 imágenes
  por vídeo** y reutiliza imágenes con `crop` para planos distintos (detalle, plano cerrado…).
  Si una parte continúa en el mismo lugar, reutiliza imágenes de la parte anterior (están en el repo).
- Mantén a los personajes consistentes describiéndolos igual en cada prompt (ropa, pelo, edad).
- Descarga cada imagen con `curl -sfL -o img/x.png <image.url>`.
- Si se acaban los créditos: reutiliza imágenes de partes anteriores con otros `crop` y publica igualmente;
  avisa al usuario.

## 4. Montaje
```
python3 engine/narrate.py stories/<id>/pN/story.json stories/<id>/pN
python3 engine/render.py stories/<id>/pN stories/<id>/pN/ig.mp4 --vote "Dale like al comentario A o B"
python3 engine/render.py stories/<id>/pN stories/<id>/pN/yt.mp4 --vote "Comenta A o B"
python3 engine/thumbnail.py stories/<id>/pN stories/<id>/pN/thumb
```
(en un final usa `--vote "Síguenos para la próxima historia"`).
Antes de publicar, revisa 4–5 fotogramas (`--stills`) mirándolos: subtítulos legibles, tarjetas A/B bien.
**Sin marca de agua de ningún tipo.**

## 5. Publicar
Haz commit y push del vídeo, la portada y la miniatura. URL pública:
`https://raw.githubusercontent.com/<owner>/historias-impactantes/main/<ruta>`.

- **Instagram** `create_video_post`: `video_url` (ig.mp4), `cover_url` (thumb_cover.jpg), `caption`,
  `share_to_feed: true`, `is_ai_generated: true`. Después, dos `create_comment` en ese `media_id`:
  "🅰️ A: <opción A> — dale like si eliges esta" y "🅱️ B: <opción B> — dale like si eliges esta".
  Guarda los IDs de ambos comentarios en `state.json`.
- **YouTube** `upload_video`: yt.mp4, `privacy_status: public`, `made_for_kids: false`, título ≤100
  caracteres ("<Título> — Parte N | ¿Qué harías tú? #shorts"), descripción con la sinopsis + "Comenta A o B:
  A) … B) …" + hashtags; después `update_video_thumbnail` con thumb_yt.jpg. (La API no deja al canal
  comentar en su propio vídeo: la votación va por comentarios "A"/"B".)
- **TikTok** `create_video_post`: yt.mp4 con caption "<Título> — Parte N. ¿A o B? Comenta 👇 #historias
  #misterio #terror #historiasdemiedo #casosreales". Si falla (dominio no verificado) o sale privado,
  apúntalo en `state.json` y en el aviso al usuario, con el vídeo listo para subir a mano.
- Final de historia: en lugar de los comentarios A/B, un comentario "¿Qué historia queréis ahora? 👇".

Descripción (caption) de cada vídeo: 1–2 frases gancho + "Elige: 🅰️ … / 🅱️ …" + "La opción más votada
decide la Parte N+1" + hashtags (#historias #misterio #terror #historiasdemiedo #elijetuhistoria).

## 6. Cerrar
- Actualiza `state.json` (parte, IDs, fecha, opciones, resumen de lo que pasó para mantener la continuidad)
  y haz push.
- Borra del repo vídeos .mp4 de más de 3 días (ya están publicados) para que el repo no crezca.
- Manda al usuario un resumen corto: qué se publicó, enlaces, votos de la parte anterior, cualquier fallo.
