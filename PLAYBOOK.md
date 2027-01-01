# Historias Impactantes: manual de producción automática

Canal de historias interactivas de misterio/terror en español ("elige tu camino"). Cada vídeo es una
parte de una historia; acaba con dos opciones A y B, la audiencia vota y la opción ganadora decide la
parte siguiente. Se publican **2 vídeos al día**: **14:00** y **21:30** (hora de España), como **Reels de Instagram y Shorts de YouTube**.
El dueño ya ha aprobado la calidad (El faro P1) y quiere que se publique solo, sin pedirle permiso cada vez.

Cuentas: Instagram `histo_riasimpactantes`, TikTok `@Arni0044_` (nombre: histo_riasimpactantes),
YouTube `histo_riasaltas`. Publicación a través del conector **Windsor.ai for Social Media**.

## 0. Preparar el entorno
1. Clona este repositorio y ejecuta `bash engine/setup.sh` (8–10 min la primera vez: profundidad, voz clonada, etc.).
2. **Voz del canal = la voz del dueño, clonada.** Su muestra está en SU Google Drive (privada, NUNCA la subas al repo):
   archivo `voz_referencia.ogg`, id `1-yW4H95SyVYF7wLHcV0Hd_rZ7P5MPj8A` (carpeta "Historias Impactantes").
   Descárgala con el conector de Google Drive (`download_file_content`), guárdala como `/home/claude/voice/voz.ogg` y crea la referencia:
   `ffmpeg -y -i /home/claude/voice/voz.ogg -ss 2 -t 14 -ac 1 -ar 24000 /home/claude/voice/ref.wav`
   Estilo de voz (10 dic, petición del dueño): **tono tranquilo y constante, voz delante y con volumen**, como la voz de los
   vídeos de referencia → exaggeration 0.25, cfg 0.5, temperature 0.5 + tratamiento "voz cercana" (recupera agudos, compresión).
   Ya es el valor por defecto en narrate.py. NO volver al estilo dramático (subía y bajaba demasiado el tono).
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

## 3. Dibujos (MÉTODO ACTUAL: motor vectorial 2D, `engine/vec.py`)
El dueño quiere **dibujos 2D tipo "El mensaje de mamá"** (vector limpio, caras con media cara en sombra, ojos
almendrados que parpadean), **algo que se mueva en cada fotograma** y nada deformándose. Ya NO se usan imágenes
de IA de Figma ni la cámara 3D de profundidad (deformaba las caras).
- Cada beat lleva `"vscene": {"scene": <escena>, "actors": [...], "snow": bool, "bg_blur": n, "opts": {...}}`.
- Escenas que hay: island (`fg` roca delante, `boat`, `lit` faro encendido), harbour, hill, deck, jetty (escalera
  del acantilado), kitchen, tower (exterior desde abajo, `shadow`, `window_lit`), gate, stair (escalera de caracol),
  lamp (sala de la linterna, ventana rota), log (diario + pizarra), west (embarcadero oeste: `wave`, `light`,
  `gallery`), pegs (impermeables), door (puerta de noche), black. Para una historia nueva, dibuja escenas nuevas
  en `vec.py` con el mismo estilo (formas planas, degradados suaves, todo apoyado en el suelo: nada flotando).
- Actores: `{"name": joseph|james|thomas|donald|captain|sailor1|sailor2, x, y (pies), h, view front|back, expr
  neutral|worried|scared|shout, lantern, flare, arm, enter slide_up|slide_left|pop|fade, word, exit_word, expr_word/expr_to}`.
  Primer plano: `{"kind": "bust", "name": ..., "expr": ...}` con `bg_blur: 5`.
- `opts.zoom` + `opts.focus [x,y]` encuadran un detalle. **Para un círculo rojo pon `focus` = el mismo punto que
  el círculo**: así cae siempre encima del objeto.
- **Coherencia**: el faro siempre es `station()` (torre blanca + casa larga pegada a su base) sobre la isla grande
  `island_mass()`. Nunca dibujes otro faro distinto ni casas o personas flotando.
- Revisa SIEMPRE una foto de cada beat (`render.py --stills t1,t2,…`) antes del render final.

## 4. Montaje
```
python3 engine/narrate.py stories/<id>/pN/story.json stories/<id>/pN   # voz clonada (≈12–15 min; NO a la vez que un render)
python3 engine/thumbnail.py stories/<id>/pN stories/<id>/pN/thumb      # portada (sale 0,3 s al inicio del vídeo)
python3 engine/render.py stories/<id>/pN stories/<id>/pN/ig.mp4 --vote "Dale like al comentario A o B"
python3 engine/render.py stories/<id>/pN stories/<id>/pN/yt.mp4 --vote "Comenta A o B"
```
(en un final usa `--vote "Síguenos para la próxima historia"`).
- Música de fondo baja, la voz siempre delante. Efectos de sonido = **grabaciones reales** de `engine/sfx/` (CC0, SFXMint):
  creak, door, knock, gate, thump, bang (golpe de ventana), glass, impact, boom, thunder, heartbeat, footsteps,
  stairs (escalera de hierro), riser, splash, gust, crackle, match, paper, rock. Viento y mar de fondo también reales.
  Nunca usar sonidos sintéticos con tono (sonaban a gemidos). **Sin whoosh en los cortes** (suena "shhh"). **Sin marca de agua de ningún tipo.**
- Duración 75–95 s (máx. 3 min). Vertical 1080×1920. Subtítulos: frase en gris, palabra que se dice en blanco.

## 5. Publicar
Haz commit y push del vídeo, la portada y la miniatura. URL pública:
`https://raw.githubusercontent.com/<owner>/historias-impactantes/main/<ruta>`.

- Usa URLs raw fijadas al SHA del commit (`.../historias-impactantes/<sha>/<ruta>`) y comprueba el md5: la de `main` tarda en actualizarse.
- **Instagram (Reels)** `create_video_post`: `video_url` (ig.mp4), `cover_url` (thumb_cover.jpg), `caption`,
  `share_to_feed: true`, `is_ai_generated: true`. Después, dos `create_comment` en ese `media_id`:
  "🅰️ A: <opción A> — dale like si eliges esta" y "🅱️ B: <opción B> — dale like si eliges esta".
  Guarda los IDs de ambos comentarios en `state.json`.
- **YouTube (Shorts)** `upload_video`: yt.mp4, `privacy_status: public`, `made_for_kids: false`, título ≤100
  caracteres ("<Título> — Parte N | ¿Qué harías tú? #shorts"), descripción con la sinopsis + "Comenta A o B:
  A) … B) …" + hashtags; después `update_video_thumbnail` (solo funciona si el canal está verificado; si no, el primer fotograma ya es la portada). (La API no deja al canal
  comentar en su propio vídeo: la votación va por comentarios "A"/"B".)
- **TikTok**: el dueño de momento solo pide Reels y Shorts; TikTok solo si lo pide.
  `create_video_post`: yt.mp4 con caption "<Título> — Parte N. ¿A o B? Comenta 👇 #historias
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

- Hessdalen (escenas hesvalley, hescamp, hesinside, hescompass; personajes researcher, researcher2). QA de voz: `vc/bin/python qa.py <dirs>` compara cada beat con el guion.
- Anticitera (escenas antsea, antunder, anthelmet, antmuseum, antgears). Subtítulos: nunca blancos sobre fondo claro; en primeros planos con barba usar caption_y 1720 (sobre el abrigo). stills.sh <dir> genera una hoja con un fotograma por frase.
- Comentarios A/B en Instagram con el formato: «🅰️ OPCIÓN A: … 🕯️ — dale ❤️ si eliges esta».
- Tunguska (escenas tgpost, tgforest, tgsky; personaje trader). Cielos de día oscuros arriba para que se lean los subtítulos blancos.
- Voynich (escenas vyvilla, vylibrary, vybook, vystudy, vytrain, vyvault; personajes dealer, analyst). Nuevo: "caption_box": true en una frase pone una banda oscura detrás del subtítulo (usar en fondos claros, p. ej. páginas de libro).
- Piedras que caminan (escenas dvplaya, dvrock, dvoffice; personaje geologist).
- Señal Wow! (escenas weear, wecomputer, weprintout, wesky, wedish, wenews; personaje analyst). Si el proceso se reinicia durante un render, comprobar cada mp4 con `ffmpeg -v error -i f.mp4 -f null -` y volver a renderizar los que fallen.
- Moáis (escenas rnisland, rnmoai, rnquarry; personajes sailor1 y captain).

## Göbekli Tepe (gobekli) — dic 2026
- Escenas GT en vec.py: gtfield (plough, stone, flints, dig/deep/bones, quarry, radar, wheat, shelter, landslide, sunset), gtpillar (brush, arms, night), gtcircle (people, buried, floor), gtlab (scan), gttimeline (mark 0/2/3), gtfire.
- Helper `_tpillar()` pilar en T con relieves (zorro, jabalí, serpientes, escorpión) o brazos/manos (arms=True). Escalas de relieves relativas al ancho del pilar.
- "¿Qué haces?" corto a veces alucina coletilla → usar "Y ahora, ¿qué haces?" con seed.

## Nazca (nazca) — dic 2026
- Escenas NZ: nzdesert (line, sunset, stakes, pots, broom, walk), nzair (fig=hummingbird/monkey/spider, all, reveal, ai, nlines, ntrap, shadow), nzplane (usar dolly_in, no truck), nzmap (grow). Personaje nuevo "historian" (años 40).
- No correr qa.py mientras narra otra parte: el kernel mata procesos por memoria.

## Terracota (terracota) — dic 2026
- Escenas TC: tcfield (well, head, arrows), tcpit (paint, fade, hall, dust, archer), tcsoldier (paint, fade, weapon), tcmound (scan, mercury, night), tctomb (crossbows), tcscroll. Helper `_tcsoldier()` y `_farmer70()`; personaje "farmer70".

## Stonehenge (stonehenge) — dic 2026
- Escenas SH: shplain (sunrise, crowd, night), shclose (sample), shmap (route=preseli/scotland/sarsen; mapa de Gran Bretaña GB_COAST), shpreseli (quarry), shsledge (people), shfeast. Helpers `_stonehenge()`, `_stone()`, `_neolithic()`.
- Las tarjetas A/B recortan el centro: renderizar con zoom/focus sobre la acción.

## Piri Reis (pirireis) — ene 2027
- Escenas PR: prmap (notes, magnifier, compare, south, missing), prpalace (night), prlibrary (open, crate), prship (galera otomana), price (Antártida). Helper `_pr_map()`.
- Nunca encadenar narrate + render dentro de un comando en primer plano de más de 10 min: usar nohup y comprobar después (un timeout mató una narración a medias).
