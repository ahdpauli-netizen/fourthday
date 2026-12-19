# Caption guide (@fourthday_)

Every queued image (`queue/<folder>/`) needs a `caption.txt` before it can be posted.
`meta.json` beside it has the source title, description, credit and link.

## Caption format and extra posts (Adriano approved 2026-12-16) — THIS WINS over every format below

**Captions: at most 3 lines, Portuguese only** (no English block, no 🔭/✨/📏 lines):
```
<gancho, ≤ 12 palavras>            (carrossel: termina com "Deslize ➡️")
<uma frase de ciência/curiosidade com o nome do objeto e a distância>. 📷 <crédito>
📖 "<versículo ARA>" <Ref>

#tag1 #tag2 #tag3 #tag4 #fourthday
```
Credit always stays (agency credit, or "📷 Foto: @fourthday_ · Seestar S50"). Verse with no explanation; no repeat within ~2 weeks.

**Reels also invite people to follow (Adriano, 2026-12-19):** his Reels reached hundreds of non-followers but won no
followers. Every Reel (automatic in `queue/` and manual packages in `manual/`) gets:
- a 4th caption line right after the verse: `👉 Siga @fourthday_ para mais vídeos como este.`
- on the final verse card in `roteiro.json`: `"cta": "Siga @fourthday_ para mais vídeos como este"` and `"dur": 5.5`
  (tools/estilo_webb.py draws it in orange under the verse, 1.2 s after the card appears).
Carousels and single photos keep the 3-line caption.

**Extra formats (trial for 4 weeks from 2026-12-16):**
- **1 sky alert per week ("aviso do céu")**: something people can see this week with the naked eye or binoculars,
  with the date and time in Brasília and where to look; use Adriano's own photo when possible. Goes in a Mon/Wed/Fri 18h slot.
- **1 sky calendar at the start of each month**: carousel with the month's main sky events and dates (Brasília).
- **2 AI-scene Reels per week** (Flow scene + his real photo, see `reels-ia/README.md`); never in `queue/`.
  Cut the format if they do not double the median of 180 views after 4 weeks.

## Standing rules from Adriano (2026-12-16)

- **Never share to Facebook.** Every @fourthday_ post goes to Instagram only. Automatic sharing to
  Facebook was turned off on 2026-12-16; when scheduling by hand or in the browser, check it is off.
- **His telescope is black**: any generated scene shows a black one.
- **AI-scene Reels** (Flow scene + his real photo): read `reels-ia/README.md` before making or posting one.
  They need the AI label, which `fourthday.py` does not send yet, so never put them in `queue/`.
  First one: "Essa lente discorda" (Orion), scheduled in Instagram for 2026-12-16 20h.

## Growth rules (2026-12-14) — THESE WIN over everything below, including the weekly plan

Reach was ~5 accounts per post (followers only). What reached non-followers: news (Roman first images, 158)
and Adriano's own Seestar video (331). So every post now opens with a hook and follows Instagram's 2026 rules:

1. **Hook first (gancho, 3 seconds).** Caption line 1 = one hook sentence (≤ 12 words), then a blank line,
   then the 🔭 line. The EN part starts with the same hook in English right after "🇺🇸 ".
   Use one trigger: mystery ("Este planeta passa 42 anos seguidos no escuro."), disruption (contradicts what
   people think), scale/number that shocks, or reward. Never open with the object's catalogue name, a greeting,
   or "Hoje…". The hook must be true and backed by the caption (no clickbait, no ages, rule below still holds).
2. **Reels:** scene 1 of `roteiro.json` = the hook text, `"dur": 3.5`, with zoom motion; scene 2 names the
   object. The renderer adds an original ambient soundtrack by itself (no `--mute`). Reels go out as Trial
   Reels (non-followers first) while `TRIAL_REELS: "1"` in post.yml.
3. **Exactly 5 hashtags** (Instagram limit since Dec 2025; the publisher drops any extra): 2–3 specific topic
   tags (object, telescope), 1 broad PT tag (#astronomia or #astrofotografia), and #fourthday. No #reels, no
   #space-type mega tags.
4. **Keywords > hashtags:** say the searchable words plainly in the first lines (object name, "James Webb",
   "nebulosa", "galáxia", "astrofotografia").
5. **Carousel slide 1** carries the hook as large text when possible; caption line 1 ends with "Deslize ➡️".
6. **Originality:** Instagram does not recommend accounts that mostly repost others' images. Prefer Adriano's
   own Seestar photos and anything he films; agency images need our own edit (Reel with motion/text, carousel
   with our explanation), never a bare repost.

## Weekly plan and caption format (Adriano, 2026-12-14) — THIS WINS over everything below

**Plan (Adriano, 2026-12-14 evening): a Reel Monday to Friday at 12h, a carousel Mon/Wed/Fri at 18h (Brasília).**
The publisher picks by time of day: before 16h the oldest captioned folder with `video.mp4`, after 16h the oldest with `image-2.jpg`…
- **Reel**: a queue folder with `roteiro.json`; the "Render videos" workflow turns it into `video.mp4` (tools/estilo_webb.py, 1080x1920, @nasawebb style).
- **Carousel**: one folder with `image.jpg` + `image-2.jpg` … `image-6.jpg`, one theme.
- **Mostly Adriano's own Seestar photos, as variations** (new crop, filter, theme and caption each time): originals in
  /mnt/project-files/fourthday/minhas-fotos/selecionadas/; tools/seestar_slide.py (4:5 slides) and tools/seestar_stretch.py (Reel sources).
A single image is only a fallback when no Reel is ready at 12h.

**Caption = science, curiosity, ONE Bible verse with no explanation, then English.**
No opening reflection line, no 🙏 application, no explaining what the verse means. The verse must relate to the image (light, stars, heavens, fire, creation, seeing, darkness and light, etc.) and stand on its own. Whole Bible, varied books; no repeat of a verse within ~2 weeks (`git log --all -S"<ref>"`).

```
🔭 <Nome do objeto>
<1–2 frases: o que é e o que se vê.>
✨ Curiosidade: <um fato marcante.>
📏 Distância: <valor> anos-luz
📷 Crédito: <crédito completo>

📖 "<versículo, ARA>" <Ref>

🇺🇸 <Object name>
<Same 1–2 sentences.>
✨ Fun fact: <same fact.>
📏 Distance: <value> light-years
📷 Credit: <full credit>

📖 "<verse in English>" <Ref>

#hashtags (exactly 5, see Growth rules)
```
Carousel: the description and curiosity cover the theme; list the slides in one short line ("➡️ Deslize: …").
Video: same caption; `roteiro.json` scenes are short factual phrases (one per scene, PT), 3–4 photo scenes of the same image (zoom/focus/callout) and a final `card` with the verse text and `"sub": "<Ref> · @fourthday_"`. Image path in the roteiro is `"img": "image.jpg"`, `"grade": "leve"`. Keep ~18 s.

---
Older rules below still apply where they do not conflict (no ages, no B&W, credits, length ≤ 2,200).

## Shape

```
🔭 <Nome do objeto em português>

<1–2 frases: o que é e o que se vê.>
✨ Curiosidade: <um fato marcante, em uma frase.>

📏 Distância: <valor> anos-luz
📷 Crédito: <crédito completo da fonte>

🇺🇸 <Object name in English>
<Same 1–2 sentences in English.>
✨ Fun fact: <same fact.>
📏 Distance: <value> light-years
📷 Credit: <full source credit>

🙏 <2–3 linhas curtas: a imagem, a chave do texto bíblico e algo para fazer ou responder hoje.>
"<versículo, ARA>" <Ref>

🙏 <same application in English.>
"<verse in English>" <Ref>

#astrofotografia #astrophotography #<object> #<telescope> #space #universo ...
```

## Short captions, practice and the whole Bible (Adriano, 2026-10-28)

These rules come first; where they conflict with older text in this guide, they win.
1. **Short.** Description in 1–2 sentences. Opening reflection in one line. The 🙏 block in 2–3 short
   lines plus the verse. If something can be cut without losing the point, cut it.
2. **Tone.** The light irony always comes with real biblical depth and a lightness that turns into
   **practice**: something the reader can do or answer today, never just theory. The verse is the
   reasoning, not decoration: look for the detail in the text that becomes the key (e.g. with Gideon,
   the command came BEFORE the fleece, Jz 6:14).
3. **The whole Bible.** Vary characters and narratives, not only verses about the sky: patriarchs,
   judges, kings, prophets, women of the Bible, the Gospels, apostles, wisdom books, Revelation.
   Do not repeat the same character or verse within ~2 weeks (check with `git log --all -S"<ref>"`
   and by the character's name).

Short example (RCW 120, a bubble whose pressure makes new stars at its edge):
```
🔭 RCW 120

O aperto não apagou a luz. Foi nele que ela nasceu.
Uma estrela quente no centro empurra o gás para fora, e nas bordas comprimidas nascem novas estrelas.
✨ Curiosidade: o azul é poeira fria, invisível aos olhos, captada pelo telescópio APEX.
...
🙏 José foi vendido, preso e esquecido. Só depois disse aos irmãos: "vós intentastes o mal, Deus o tornou em bem".
Qual aperto de hoje você pode entregar a Deus em vez de ressentir?
"Vós, na verdade, intentastes o mal contra mim; porém Deus o tornou em bem." Gn 50:20
```

## The 3 pillars (Adriano, 2026-10-10)

Every post has three parts:
1. **God's power revealed in creation**: the image and the short description.
2. **A curiosity** about the object (✨ line).
3. **A biblical principle applied to the post** (🙏 block).
   The pillars are NOT written as labels in the caption (no "Poder de Deus / Curiosidade / Princípio" headings);
   only the ✨ Curiosidade label stays. The 🙏 block is plain text, no "Princípio:" label. Not a loose verse: 1–2 sentences that
   take what the image shows and apply it to a biblical truth, then the verse that supports it.
   Any book, Genesis to Revelation (ARA in Portuguese). Vary the verses between posts.
   Adriano's example: stars being born cannot hide inside the dust (Webb sees them in infrared),
   just as we cannot hide from God's presence; "Para onde me ausentarei do teu Espírito?
   Para onde fugirei da tua face?" Sl 139:7.

## Voice of the opening line and the 🙏 application (Adriano, 2026-10-19)

Replaces the 2026-10-10 "plain" tone. Both the opening reflection and the 🙏 block are written in
Adriano's theological voice:
- Short, weighty sentences. Inversion of the obvious ("não é X, é Y").
- One question that provokes the reader, aimed at them and tied to the verse (e.g. "O que em você ainda precisa cair na terra para dar fruto?"). Adriano rejected a speculative "E se cair for justamente o caminho?".
- Christ at the center; Scripture as the base (the verse supports the point, not decoration).
- Images of light, fire and the secret place.
- A small, elegant dose of irony about human pride. No exaggeration, no sermon tone,
  never mocking anyone, no jokes or slapstick, no pastor/priest clichés ("irmãos", "amados").

Opening reflection: one short line (PT) right after the 🔭 title and a blank line, before the description;
the same in English right after the 🇺🇸 title line.
Example (Crab Nebula):
"Uma estrela morreu aqui. E ainda não parou de brilhar."
"🙏 Não é o fim da estrela, é semente. O que sobrou dela acende a nuvem inteira, e Cristo chamou isso
de grão de trigo. O que em você ainda precisa cair na terra para dar fruto?" + Jo 12:24.

## Adriano's own photos (meta.json has "own_photo": true)

Photos he took with his Seestar S50 telescope (pool in `mine/`, one goes into the queue each day).
Same caption pattern. The title is in `title_pt`. Credit line:
"📷 Foto: @fourthday_ · Telescópio Seestar S50" / "📷 Photo: @fourthday_ · Seestar S50 telescope".
Add #seestar #seestars50 #astrofotografiaamadora #amateurastronomy to the hashtags.

## Rules

- No ages or "X years ago" for any phenomenon (no "this crater is 200 million years old", "the collision began 700 million years ago", no historical dates). Distances in light-years are fine. Exception: a recent event with a concrete date (e.g. a meteorite that fell on day X), used sparingly so the account never feels like a news feed.

- If a queued image is not a good post (charts, panels with text, B&W), delete its folder and add its key to `rejected` in `history.json` with a short reason, so it never comes back.

- Never a black-and-white image on its own (the script already skips them). Black and white is
  allowed only as the 2nd slide of a carousel: the colour image first, then the same photo in
  black and white to reveal the science behind it (`python fourthday.py carousel queue/<folder>`
  creates `image-2.jpg`). Carousels are optional; use one only when the comparison tells something.
  When there is a 2nd slide, the caption says what it shows ("Arraste para o lado…" / "Swipe…").

- Portuguese (BR) first, then English. Science content, then the applied principle (always present).
- Facts come from `meta.json` (description, distance). If the distance is not given there, use a well-established value and say "cerca de / about"; if unsure, leave the distance line out.
- Credit exactly as the source gives it. Always credit ESA, ESO and NOIRLab in full (e.g. "ESA/Webb, NASA & CSA, …"). NASA images: "NASA" plus the named centre or photographer.
- Read the whole description for extra credit lines (e.g. "Processing: …", "CC-BY …") and include them.
- When the image is the Sun or the Moon, Gn 1:16 ("os dois grandes luzeiros") fits especially well as the principle verse.
- Short (see 2026-10-28 rules); never over 2,200 characters, and exactly 5 hashtags (Instagram limit since Dec 2025).
- No links (they are not clickable in Instagram captions).
- Vary the opening sentence, the 🙏 verse and the hashtag set from post to post (keep a few fixed tags like #fourthday #quartodia, rotate the rest) so captions never read as a template.
- Before writing a caption, check the subject against recent posts (history.json titles and the queue). If the same object or the same kind of scene (e.g. aurora from orbit) was posted in the last ~2 weeks, reject it (history.json "rejected") and run Prepare images again with a `source` input so no extra own photo is added.
