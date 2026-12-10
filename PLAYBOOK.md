# Historias Impactantes: manual de producción automática

Canal de historias interactivas de misterio/terror en español ("elige tu camino"). Cada vídeo es una
parte de una historia; acaba con dos opciones A y B, la audiencia vota y la opción ganadora decide la
parte siguiente. Se publican **2 vídeos al día**: **14:00** y **21:30** (hora de España).

Cuentas: Instagram `histo_riasimpactantes`, TikTok `@Arni0044_` (nombre: histo_riasimpactantes),
YouTube `histo_riasaltas`. Publicación a través del conector **Windsor.ai for Social Media**.

## 0. Preparar el entorno
1. Clona este repositorio y ejecuta `bash engine/setup.sh` (8–10 min la primera vez: profundidad, voz clonada, etc.).
2. **Voz del canal = la voz del dueño, clonada.** Su muestra está en SU Google Drive (privada, NUNCA la subas al repo):
   archivo `voz_referencia.ogg`, id `1-yW4H95SyVYF7wLHcV0Hd_rZ7P5MPj8A` (carpeta "Historias Impactantes").
   Descárgala con el conector de Google Drive (`download_file_content`), guárdala como `/home/claude/voice/voz.ogg` y crea la referencia:
   `ffmpeg -y -i /home/claude/voice/voz.ogg -ss 2 -t 14 -ac 1 -ar 24000 /home/claude/voice/ref.wav`
   Estilo de voz elegido por el dueño: **B (dramática)** → exaggeration 0.75, cfg 0.35 (ya es el valor por defecto).
3. Lee `state.json`.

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

## 2. Escribir el guion (`stories/<id>/pN/story.json`, formato v3 por "beats")
Copia la estructura de `stories/el-faro/p1/story.json` (es la referencia de calidad). Reglas:
- **Gancho brutal en la primera frase** (ej. "Tres hombres desaparecieron de esta isla en una sola noche.").
- Segunda persona, frases cortas. **Un beat = una frase o media frase = un plano** de 1,5–4 s (25–32 beats,
  ~200–230 palabras, 75–95 s). Nunca un plano de más de 5 s: si una frase es larga, pártela.
- Cada beat: `img`, `crop` (encuadre dentro de la imagen), `move` (dolly_in, dolly_out, push_focus, truck_left,
  truck_right, crane_up, crane_down, orbit_left, orbit_right): alterna movimientos, no repitas dos seguidos.
- Efectos sincronizados con palabras (`fx` con `word`): `circle` (rodear en rojo un detalle clave), `title`
  (lugar · año al principio), `lightning`, `flash`, `redflash`, `shake`, `phone` (notificación/chat de móvil con
  `underline_word` para subrayar en rojo). Sonido (`sfx`): `impact` en revelaciones, `thump`, `heartbeat`, `riser`.
  Comprueba siempre con `--stills` que los círculos caen encima del objeto.
- `particles` (snow/rain/none; en interiores pon "none" en el beat), `fog`, `flicker` (luces cálidas que parpadean).
- Voces: todo lo narra la voz clonada del dueño. Para un personaje que grita/habla, `voice: male2` (más intenso).
  Si una frase sale con una palabra rara (la narración imprime la transcripción de cada frase), cambia `seed` en ese beat
  o reescribe la frase y vuelve a ejecutar narrate.py (solo regenera las frases que cambian).
- Final: beats con `"end": true` → "Alguien está arriba. ¿Qué haces?" / "La A: …" (`cards: "A"`) /
  "O la B: …" (`cards: "AB"`) / "Sígueme para ver la parte N+1." En el final de la historia `"final": true`.

## 3. Ilustraciones (estilo OBLIGATORIO)
Genera con Figma `generate_image`, **modelo `gemini-3.1-flash-image`**, width 1152 × height 2048, en el
archivo Figma `aJ4oNwFqoO9xMG9szKrLCB` (crea sesión con `create_session` primero). Empieza SIEMPRE el prompt con:

> Stylized digital illustration for an animated storytelling short: clean simplified shapes, cel shading with soft
> gradients, simple smooth cartoon faces with minimal features, thin dark outlines, warm cinematic moody lighting,
> rich but muted colours (not photorealistic, no text).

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
python3 engine/thumbnail.py stories/<id>/pN stories/<id>/pN/thumb      # primero: el vídeo abre con la portada
python3 engine/narrate.py stories/<id>/pN/story.json stories/<id>/pN   # voz clonada (≈12–15 min por vídeo en CPU)
python3 engine/render.py stories/<id>/pN stories/<id>/pN/ig.mp4 --vote "Dale like al comentario A o B"
python3 engine/render.py stories/<id>/pN stories/<id>/pN/yt.mp4 --vote "Comenta A o B"
```
(en un final usa `--vote "Síguenos para la próxima historia"`).
El render hace cámara 3D con profundidad (MiDaS), cámara en mano, grano, agua que se mueve (`water`), cielo (`sky`),
relámpagos (`storm`), personajes que respiran (`breath`), cortes con whoosh, música y efectos. Algo cambia en cada fotograma.
Revisa con `stories/el-faro/p1/story.json` como modelo de cómo marcar cada beat. Antes de publicar,
revisa 6–8 fotogramas (`--stills`) mirándolos. **Sin marca de agua de ningún tipo.** El render aplica además un filtro de dibujo (`toon`) a cada plano.
No hagas planos que amplíen una cara a toda la pantalla: las imágenes son pequeñas y salen borrosas; usa planos medios.
No pongas efectos 'whoosh' en los cortes (suenan a 'shhh' al final de cada frase).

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
