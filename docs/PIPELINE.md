# Pipeline & Occasion Recipes

> Status: **planned** — Phase 1 (template engine), Phase 4 (pipeline).

## Recipes
One YAML per occasion in `backend/pn_studio/pipeline/recipes/`. Each defines:
- default style for option **A** and option **B**
- music mood, colour grade, overlays
- intro/outro text templates (English + Hindi)
- which photos get AI motion (max **2 AI clips** per video on the dev GPU)
- motion prompts, pacing (seconds per photo), transition type

Occasions: Wedding Anniversary, Wedding, Birthday, Diwali, Christmas, Eid, Raksha Bandhan,
Baby's First Year, Memorial/Tribute, Friendship, General Memories.

### Example: Wedding Anniversary
- **A = Romantic:** warm grade, slow zoom, soft crossfades, rose-petal overlay, gentle piano
- **B = Memories:** slight vintage grade, slower pacing, film grain, nostalgic strings
- Title: `Happy {years}th Anniversary {names}`
- AI motion prompt: "the couple smiles gently, soft breeze, slow cinematic push-in, natural movement, faces unchanged, realistic"

## Preview (cheap)
Template-only (no GPU AI), 480p, watermark "PN Studio AI – Preview", ~10 s each, two options A/B, made in seconds.
Max 2 preview rounds.

## Final
1. AI clips for chosen photos (user photo = first frame)
2. Face check — cosine similarity ≥ threshold (config, default 0.6); else retry with new seed (max 2); else Ken Burns fallback
3. Assemble with FFmpeg (clips + photo motion + music + text)
4. 720p (scale/upscale), loudness-normalised music
5. Intro + outro card "Made with PN Studio AI" (removable for paid users later)
6. Log every engine call in `ModelRun`

Different people in different photos → animate each photo separately and edit together.
Combining people into one AI scene = later experimental feature behind a flag.
