# MODELS.md — which AI models we use, and may use

Rule: every model must be **free** and **allowed for a paid product** (our credits).
Models that are non-commercial or research-only are **not used** in the product.
Checked 2026-12-17 from each project's LICENSE file / Hugging Face licence tag.
Re-check before the paid launch (Phase 15) — licences change.

We never claim "same quality as Higgsfield / Seedance / Kling". Those are paid cloud
systems on large GPUs. We say what we measured (see `docs/BENCHMARKS.md` later).

## In use now

| Model | What for | Code licence | Weights licence | OK for paid use? | Size on disk | Runs on RTX 3050 6 GB? |
|---|---|---|---|---|---|---|
| **Wan2.2 TI2V 5B** (FastWan, via WanGP) | text/photo → video, main engine | Apache-2.0 | Apache-2.0 | ✅ yes | ~15 GB (model + VAE + umt5 encoder) | ✅ 480p ~3 min, 720p ~5–6 min per 4 s shot |
| **RIFE 4.26** (via WanGP) | smoother motion (frame ×2) for "Best" | MIT | MIT | ✅ yes | 25 MB | ✅ |
| **Piper TTS** voices | voice-over, 9 Indian languages | MIT | per voice: CC BY 4.0 / CC BY-SA / IIT-M | ✅ mostly — **Hindi `priyamvada` is non-commercial: swap before paid launch** | ~60 MB each | ✅ CPU |
| FFmpeg | finishing, grade, music, text | LGPL/GPL build | — | ✅ yes | — | ✅ CPU |

## Checked — planned

| Model | What for | Code | Weights | Paid use? | Size | Our plan |
|---|---|---|---|---|---|---|
| **SadTalker** | talking photo (photo + voice → speaking face) | Apache-2.0 (Tencent) | MIT (HF `vinthony/SadTalker`); enhancer GFPGAN Apache-2.0, facexlib MIT | ✅ yes | ~2.5 GB + own venv | install next (fits disk) |
| **MuseTalk 1.5** | better lip-sync on a video | MIT | MIT; sd-vae-ft-mse MIT; whisper MIT; DWPose Apache-2.0; LatentSync SyncNet OpenRAIL++ (use-restrictions, commercial OK) | ✅ yes | ~6 GB + venv (TensorFlow, mmcv) | after SadTalker; mmcv must be built on Windows — tricky |
| **LTX-2.3 22B distilled** (Q4 GGUF, via WanGP) | video **with sound** at 720p | Apache-2.0 | LTX-2 Community License: free unless the company earns ≥ US$10M/year | ✅ yes (we are far below) | **~35 GB** in total (model 13 GB + Gemma-3-12B encoder 13 GB + connectors/VAE/upscaler ~9 GB) | ❌ does not fit: C: has ~27 GB free. Needs a second disk or the gpu24 server |
| **CogVideoX-2B** | text → video | Apache-2.0 | Apache-2.0 | ✅ yes | ~10 GB | not needed: weaker than Wan2.2 5B |
| **Wan2.2 14B** (t2v / i2v) | higher quality | Apache-2.0 | Apache-2.0 | ✅ yes | ~27 GB each | gpu24 / gpu80 server tier |

## Checked — limited or rejected

| Model | Why not (yet) |
|---|---|
| **HunyuanVideo / 1.5** | Tencent Hunyuan Community licence: **not allowed in the EU, UK or South Korea**, user caps. Owner decision (2026-12-17): use **only for users in India**, switched off elsewhere. Install later (disk). |
| **FramePack** | Code Apache-2.0 but runs HunyuanVideo weights → same region rule as Hunyuan. |
| **CogVideoX-5B** | CogVideoX licence: commercial use needs registration at open.bigmodel.cn and stays under 1M visits/month. Skip — 2B or Wan2.2 instead. |
| **LivePortrait** | Code MIT, but its face detector (InsightFace) weights are **non-commercial**. Only usable if we swap in our own detector. Later. |
| **MMAudio** (sound in WanGP) | Weights trained on non-commercial data sets — check before use. Not used. |
| **FlashVSR** (AI upscaler) | Apache-2.0, but needs a "Sparge" attention kernel that is not available on our Windows/RTX 3050 setup (tested 2026-12-17: fails after generation). Weights removed. |
| Higgsfield, Seedance, Kling, Veo, Sora | Paid cloud APIs → against the free-only rule. Could be an optional premium engine later, off by default. |
