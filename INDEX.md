# START HERE — YTAutomation Documentation Index

**Last Updated:** February 21, 2026  
**Status:** ✅ Production-Ready with YouTube Upload

---

## ��� Quick Navigation

**Choose your path:**

| If you want to... | Start here |
|-------------------|------------|
| **Get started NOW** | [QUICKSTART.txt](#quickstart) → 5-minute setup |
| **Understand the system** | [README.md](#readme) → Complete user guide |
| **See what's built** | [COMPLETE.txt](#complete) → Feature checklist |
| **Review architecture** | [BUILD_STATUS.md](#build-status) → Technical specs |

---

## ��� Documentation Files

### 1. [QUICKSTART.txt](QUICKSTART.txt) {#quickstart}
**Best for:** First-time users, quick reference

- 5-minute setup guide
- Essential commands
- Daily usage workflow
- Troubleshooting quick fixes

**Start here if:** You want to generate your first video ASAP

---

### 2. [README.md](README.md) {#readme}
**Best for:** Comprehensive understanding

- **User Guidelines** — First-time setup, daily usage, customization
- **System Architecture** — 6 engines explained in detail
- **Database Schema** — Complete field reference
- **Configuration Deep-Dive** — Every setting explained
- **Visual Effects** — How karaoke subtitles + effects work
- **Troubleshooting** — Detailed solutions for common issues
- **Performance** — Expected timings, optimization tips
- **Development** — File-by-file guide, adding features

**Start here if:** You want to understand the entire system

---

### 3. [COMPLETE.txt](COMPLETE.txt) {#complete}
**Best for:** Feature inventory, plain-text reference

- Complete file listing with status
- Feature matrix (what's implemented)
- Visual effects deep-dive
- Architecture innovations
- Usage examples
- Customization points

**Start here if:** You want a bird's-eye view of capabilities

---

### 4. [BUILD_STATUS.md](BUILD_STATUS.md) {#build-status}
**Best for:** Technical specs, architecture review

- Project structure tree
- 6-engine pipeline diagram
- Feature matrix tables
- Technical specifications
- Performance metrics
- Innovation highlights
- Customization points reference

**Start here if:** You're reviewing the technical implementation

---

## ��� Quick Commands Cheat Sheet

\`\`\`bash
# ═══════════════════════════════════════════════
# FIRST-TIME SETUP
# ═══════════════════════════════════════════════
pip install -r requirements.txt
python validate_setup.py


# ═══════════════════════════════════════════════
# GENERATE VIDEOS
# ═══════════════════════════════════════════════

# Full pipeline (topic → script → audio → images → video → upload)
python main.py --new

# Resume interrupted project
python main.py

# View all projects
python main.py --status


# ═══════════════════════════════════════════════
# BATCH UPLOAD
# ═══════════════════════════════════════════════

# Upload all rendered videos (RENDER status)
python upload.py

# Upload specific video
python upload.py --id 12

# Dry run (preview without uploading)
python upload.py --dry-run


# ═══════════════════════════════════════════════
# INSPECT DATABASE
# ═══════════════════════════════════════════════
python -c "
from database import get_session, Video
s = get_session()
for v in s.query(Video).order_by(Video.id.desc()).limit(5):
    print(f'{v.id}: {v.title} [{v.status.value}]')
    if v.youtube_id:
        print(f'  → https://youtu.be/{v.youtube_id}')
s.close()
"
\`\`\`

---

## ���️ System Overview

### The 6 Engines

\`\`\`
┌─────────────────────────────────────────────────────────┐
│                     YTAutomation                        │
│                   Text-to-Video Pipeline                │
└─────────────────────────────────────────────────────────┘
                             │
    ┌────────────────────────┼────────────────────────┐
    │                        │                        │
    ▼                        ▼                        ▼
┌─────────┐            ┌─────────┐            ┌─────────┐
│  BRAIN  │───────────→│  VOICE  │───────────→│  EYES   │
│ (Gemini)│            │(Kokoro) │            │(Gemini) │
└─────────┘            └─────────┘            └─────────┘
Topic + Script          4-Part TTS             5-7 Images
with SEO               + Timestamps            (Dynamic)
    │                        │                        │
    └────────────────────────┼────────────────────────┘
                             ▼
                      ┌─────────────┐
                      │    HANDS    │
                      │  (MoviePy)  │
                      └──────┬──────┘
                       Video Assembly
                       + Karaoke Subs
                       + 5 Effects
                             │
                             ▼
                      ┌─────────────┐
                      │  UPLOADER   │
                      │ (YouTube)   │
                      └──────┬──────┘
                       Private Upload
                       + SEO Metadata
                             │
                             ▼
                      ┌─────────────┐
                      │   MANAGER   │
                      │  (main.py)  │
                      └─────────────┘
                       State Machine
                       TOPIC → UPLOAD
\`\`\`

---

## ��� What You Get

Each generated video includes:

✓ **30-60 second duration** (audio-driven)  
✓ **1080×1920 vertical** (YouTube Shorts / TikTok / Reels)  
✓ **4-part narration** with dramatic pauses:
  - Hook (scroll-stopper)
  - Quote (Stoic wisdom)
  - Elaboration (3-4 sentences)
  - CTA (call-to-action)

✓ **5-7 AI-generated images** (count varies per topic)  
✓ **Karaoke word-sync subtitles** (2 rows × 3 words, amber highlight)  
✓ **5 randomized visual effects** (Flakes, Rays, Glow, Grain, Ken Burns)  
✓ **Pinned background music** + thunderstorm overlay  
✓ **Fade-to-black ending** (cinematic closure)  
✓ **YouTube upload** (private, with SEO-optimized title/description/tags)  

---

## ��� Output Structure

\`\`\`
output/
└── video_1/
    ├── voiceover.wav              ← 4-part narration with pauses
    ├── voiceover.timestamps.json  ← Word-level timing for karaoke
    ├── images/
    │   ├── scene_1.png            ← 5-7 high-res vertical images
    │   ├── scene_2.png
    │   └── ...
    └── short_1.mp4                ← FINAL VIDEO (ready for YouTube)

YouTube: https://youtu.be/XXXXXXXXXXX (private upload)
\`\`\`

---

## ⚙️ Configuration Files

| File | Purpose | What to Edit |
|------|---------|--------------|
| [config.py](config.py) | Central settings | URLs, audio/video specs, effects, pauses |
| [prompts.py](prompts.py) | Gemini prompts | Topic criteria, script structure, image style |
| [engines/hands.py](engines/hands.py) | Video assembly | Effects logic, caption positioning |
| [database.py](database.py) | State machine | Status enum, schema (rarely edited) |

---

## ��� Key Features

### ✨ Recently Added (February 2026)

- **YouTube Upload** — Automatic private upload with OAuth 2.0
- **SEO Metadata from LLM** — Title, description with hashtags, 8-12 tags
- **Token Caching** — One-time OAuth consent, then silent token refresh
- **Batch Upload Script** — \`upload.py\` for bulk uploading rendered videos
- **Dynamic Image Count** — LLM decides 5-7 images per video
- **4-Part TTS** — Hook → Quote → Elaboration → CTA with pauses

### ��� Core Features

- **Karaoke Subtitles** — 2×3 word layout, amber highlight, word-synced
- **5 Visual Effects** — Flakes, Rays, Glow, Grain (randomized per scene)
- **Ken Burns + Vignette** — All scenes get zoom/pan + darkened edges
- **Pinned BGM** — _pinned_bgm.m4a + _thunder.m4a overlays
- **Fade-to-Black** — Professional 1.2s ending
- **Crash Recovery** — 7-state machine resumes from any interrupted stage

---

## ��� Typical Workflow

### First-Time Setup (10 minutes)
1. \`pip install -r requirements.txt\`
2. Edit \`config.py\` → Set Gemini URLs + Chrome profile
3. Create Google Cloud project → Enable YouTube API → Download \`client_secret.json\`
4. \`python validate_setup.py\`
5. \`python main.py --new\` (browser opens for YouTube consent **once**)

### Daily Usage (8-15 min per video)
1. \`python main.py --new\` → Wait for completion
2. Check \`output/video_N/short_N.mp4\`
3. Video auto-uploaded to YouTube (private)
4. Review in YouTube Studio → Adjust publish schedule

### Batch Upload (if you have pre-rendered videos)
1. \`python upload.py\` → Uploads all RENDER-status videos
2. \`python upload.py --id 12\` → Upload specific video

---

## ��� Need Help?

| Problem | Where to Look |
|---------|---------------|
| Setup issues | [QUICKSTART.txt](QUICKSTART.txt) → Troubleshooting section |
| Chrome crashes | [README.md](README.md) → Chrome Issues |
| Gemini errors | [README.md](README.md) → Gemini Issues |
| TTS problems | [README.md](README.md) → TTS Issues |
| Video rendering hangs | [README.md](README.md) → Video Rendering Issues |
| YouTube upload fails | [README.md](README.md) → YouTube Upload Issues |
| Feature requests | [BUILD_STATUS.md](BUILD_STATUS.md) → Future Roadmap |

---

## ��� What's Inside

\`\`\`
YTAutomation/
├── main.py              ← CLI entry point
├── upload.py            ← Batch upload script (NEW)
├── config.py            ← Central settings
├── database.py          ← SQLAlchemy ORM
├── prompts.py           ← Gemini prompts
├── engines/             ← 6 modular engines
│   ├── brain.py         (→ Script + SEO metadata)
│   ├── voice.py         (→ 4-part TTS + timestamps)
│   ├── eyes.py          (→ 5-7 images)
│   ├── hands.py         (→ Video + karaoke)
│   ├── uploader.py      (→ YouTube upload) ← NEW
│   └── browser.py       (Selenium helpers)
├── README.md            ← Comprehensive guide
├── QUICKSTART.txt       ← Quick reference
├── BUILD_STATUS.md      ← Technical specs
├── COMPLETE.txt         ← Feature checklist
└── requirements.txt     ← Dependencies
\`\`\`

---

## ��� Learning Path

**Beginner:**
1. Read [QUICKSTART.txt](QUICKSTART.txt) (5 min)
2. Run \`python validate_setup.py\`
3. Run \`python main.py --new\`
4. Watch your first video get generated + uploaded!

**Intermediate:**
1. Read [README.md](README.md) → User Guidelines + Basic Troubleshooting
2. Customize \`config.py\` → Adjust voice speed, pauses, effects
3. Edit \`prompts.py\` → Refine topic selection, script structure
4. Run \`python main.py --status\` to track all projects

**Advanced:**
1. Read [BUILD_STATUS.md](BUILD_STATUS.md) → Full architecture
2. Read [README.md](README.md) → Development section
3. Modify [engines/hands.py](engines/hands.py) → Add custom effects
4. Inspect database: \`sqlite3 videos.db\`
5. Review logs: \`logs/run_*.log\`

---

## ��� What's New (February 2026 Update)

### Major Features
- ✅ **YouTube Upload** — Automatic OAuth 2.0 upload to private mode
- ✅ **SEO Metadata** — LLM generates title, description, tags
- ✅ **Token Caching** — No re-consent after first upload
- ✅ **Batch Upload Script** — \`upload.py\` for bulk uploads
- ✅ **Dynamic Images (5-7)** — LLM decides optimal count

### Improvements
- ✅ **4-Part TTS** — Hook + pauses for dramatic delivery
- ✅ **Karaoke Subtitles** — 2×3 words, amber highlight
- ✅ **Per-Scene Effects** — Flakes/Rays/Glow/Grain randomized
- ✅ **Pinned BGM** — Consistent audio brand
- ✅ **Fade-to-Black** — Professional ending

---

## ��� Success Metrics

**Generated videos:** 13+ (as of Feb 21, 2026)  
**Average duration:** 30-60 seconds  
**Pipeline stages:** 7 (TOPIC → SCRIPT → AUDIO → VISUALS → RENDER → UPLOAD → FAILED)  
**Crash recovery:** ✅ Automatic resume from any stage  
**YouTube integration:** ✅ Private upload with SEO metadata  
**Token management:** ✅ One-time consent, then auto-refresh  

---

## ⚡ Quick Tips

1. **First upload:** Browser opens for Google consent — this is **one-time only**
2. **Token refresh:** Happens silently in background — no browser after first time
3. **Batch render:** Generate multiple videos, then \`python upload.py\` to upload all at once
4. **Customize pauses:** Edit \`HOOK_PAUSE_SEC\`, \`QUOTE_PAUSE_SEC\`, \`ELAB_PAUSE_SEC\` in [config.py](config.py)
5. **Change BGM:** Replace \`assets/music/_pinned_bgm.m4a\` with your track
6. **View logs:** Check \`logs/\` directory for detailed pipeline execution

---

## ��� Ready to Start?

\`\`\`bash
# 1. Validate environment
python validate_setup.py

# 2. Generate + upload your first video
python main.py --new

# 3. Check output
ls output/video_1/

# 4. View on YouTube (private)
# → Check email for YouTube Studio link
#    or check database for youtube_id
\`\`\`

---

**Status:** ✅ Production-Ready  
**Pipeline:** Fully Autonomous  
**Documentation:** Complete  
**Next Step:** \`python main.py --new\` and watch the magic! ✨
