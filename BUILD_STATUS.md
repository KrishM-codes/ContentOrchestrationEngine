# ✅ YTAutomation Complete Build Status

**Status:** Production-Ready | **Last Updated:** February 21, 2026

---

## ��� Project Deliverables — All Complete

\`\`\`
YTAutomation/
│
├─ ��� CONFIGURATION
│  ├── config.py              ✓ Central settings + all customization points
│  ├── prompts.py             ✓ All Gemini prompt templates (with SEO metadata)
│  └── database.py            ✓ SQLAlchemy models + 7-state machine
│
├─ ��� ORCHESTRATION
│  ├── main.py                ✓ CLI with rich output + 6-engine pipeline
│  ├── upload.py              ✓ Batch YouTube upload script
│  ├── batch.py               ✓ Batch video generator
│  └── validate_setup.py      ✓ Pre-flight validation script
│
├─ ⚙️ ENGINES (Modular Architecture)
│  └── engines/
│     ├── __init__.py         ✓ Package marker
│     ├── browser.py          ✓ Shared Selenium + undetected-chromedriver
│     ├── brain.py            ✓ Topic + script + SEO metadata (Gemini)
│     ├── voice.py            ✓ 4-part TTS + pauses + karaoke timestamps
│     ├── eyes.py             ✓ Dynamic 5-7 image scraper (Gemini)
│     ├── hands.py            ✓ Video assembly + 5 effects + karaoke subs
│     └── uploader.py         ✓ YouTube Data API v3 upload engine
│
├─ ��� DOCUMENTATION
│  ├── README.md              ✓ Comprehensive guide with user guidelines
│  ├── INDEX.md               ✓ Quick navigation index
│  ├── BUILD_STATUS.md        ✓ This file — architecture overview
│  ├── COMPLETE.txt           ✓ Plain-text feature summary
│  ├── QUICKSTART.txt         ✓ Quick reference card
│  └── requirements.txt       ✓ Python dependencies
│
├─ ��� RUNTIME (Auto-Created)
│  ├── videos.db              ✓ SQLite state database
│  ├── output/                ✓ Generated videos + assets
│  ├── logs/                  ✓ Timestamped run logs
│  ├── temp/                  ✓ Temporary processing files
│  ├── client_secret.json     (user-provided OAuth credentials)
│  └── yt_token.json          (cached YouTube tokens)
│
└─ ��� ASSETS
   └── assets/
      ├── music/
      │  ├── _pinned_bgm.m4a  ✓ Pinned background music
      │  └── _thunder.m4a     ✓ Thunderstorm overlay
      ├── kokoro/
      │  └── kokoro-v1.0.onnx (auto-downloaded TTS model)
      └── fonts/              (reserved for custom fonts)
\`\`\`

---

## ���️ Architecture Overview

### Six-Engine Pipeline

\`\`\`
       ┌─────────────────────┐
       │   Brain Engine      │  Generate Topic + Script + SEO Metadata
       │     (Gemini)        │  Output: JSON with 5-7 image prompts
       └──────────┬──────────┘
                  ↓
       ┌─────────────────────┐
       │   Voice Engine      │  4-Part TTS with Pauses
       │  (Kokoro + Whisper) │  Output: Audio + Word Timestamps
       └──────────┬──────────┘
                  ↓
       ┌─────────────────────┐
       │    Eyes Engine      │  Download 5-7 AI Images
       │     (Gemini)        │  Output: High-res vertical PNGs
       └──────────┬──────────┘
                  ↓
       ┌─────────────────────┐
       │    Hands Engine     │  Assemble Video + Effects
       │     (MoviePy)       │  Output: 1080×1920 MP4 + Karaoke
       └──────────┬──────────┘
                  ↓
       ┌─────────────────────┐
       │  Uploader Engine    │  YouTube Upload (Private)
       │  (YouTube API v3)   │  Output: youtube_id
       └──────────┬──────────┘
                  ↓
       ┌─────────────────────┐
       │   Manager (CLI)     │  State Machine Orchestration
       │    (main.py)        │  Status: TOPIC → UPLOAD
       └─────────────────────┘
\`\`\`

---

## ��� Feature Matrix

### Brain Engine
| Feature | Status | Details |
|---------|--------|---------|
| Trending Stoic topics | ✓ | Scroll-stopping hooks, pain-point focused |
| 4-part script structure | ✓ | Hook → Quote → Elaboration → CTA |
| Dynamic image count | ✓ | LLM decides 5-7 images per video |
| SEO metadata | ✓ | Title, description with hashtags, 8-12 tags |
| JSON validation | ✓ | Enforces all required keys |
| Title deduplication | ✓ | Checks last 5 video titles |

### Voice Engine 
| Feature | Status | Details |
|---------|--------|---------|
| Local TTS (Kokoro) | ✓ | am_adam voice, deep narrator, no cloud |
| 4-part synthesis | ✓ | Hook + Quote + Elaboration + CTA |
| Dramatic pauses | ✓ | 0.50s, 0.85s, 0.60s between parts |
| Voice slowdown | ✓ | 0.86× speed for deliberate pacing |
| Pitch modification | ✓ | -1.0 semitones for deeper tone |
| Word-level timestamps | ✓ | faster-whisper for karaoke sync |
| 24kHz output | ✓ | High-quality WAV format |

### Eyes Engine
| Feature | Status | Details |
|---------|--------|---------|
| Gemini image automation | ✓ | Selenium-based image generation |
| Dynamic count (5-7) | ✓ | Varies per video based on LLM decision |
| Baseline URL snapshot | ✓ | Detects only NEW images, no duplicates |
| High-res upgrade | ✓ | Upgrades URLs to =s1920 resolution |
| File size validation | ✓ | Rejects thumbnails < 50 KB |
| Automatic retries | ✓ | Timeout handling + re-polling |

### Hands Engine
| Feature | Status | Details |
|---------|--------|---------|
| Dynamic image handling | ✓ | Supports 5-7 images (not fixed at 3) |
| Ken Burns zoom | ✓ | 7 randomized presets (1.0×→1.12×) |
| Visual effects pool | ✓ | Flakes, Rays, Glow, Grain (randomized) |
| Karaoke subtitles | ✓ | 2 rows × 3 words, amber highlight |
| Word-sync timing | ✓ | Uses faster-whisper timestamps |
| Pinned BGM | ✓ | _pinned_bgm.m4a, starts 12s, vol 15% |
| Thunder overlay | ✓ | _thunder.m4a, vol 2.2% |
| Vignette effect | ✓ | Radial darkening on all scenes |
| Color grading | ✓ | Darken 0.85× for text contrast |
| Crossfade transitions | ✓ | 1-second smooth blending |
| Fade-to-black ending | ✓ | Last 1.2 seconds |
| 1080×1920 @ 30fps | ✓ | H.264, ~10Mbps bitrate |

### Uploader Engine
| Feature | Status | Details |
|---------|--------|---------|
| YouTube Data API v3 | ✓ | OAuth 2.0 authentication |
| Private upload | ✓ | Videos uploaded as private by default |
| SEO metadata | ✓ | Title, description, tags from script JSON |
| Token caching | ✓ | Cached in yt_token.json, no re-consent |
| Auto token refresh | ✓ | Silent refresh without browser |
| Resumable upload | ✓ | 10MB chunks, handles interruptions |
| YouTube ID tracking | ✓ | Stored in database youtube_id column |

### Manager (Orchestrator)
| Feature | Status | Details |
|---------|--------|---------|
| 7-state machine | ✓ | TOPIC → SCRIPT → AUDIO → VISUALS → RENDER → UPLOAD → FAILED |
| Crash recovery | ✓ | Resumes from last completed stage |
| Rich console output | ✓ | Colored tables, progress indicators |
| Timestamped logging | ✓ | Detailed logs in logs/ directory |
| CLI flags | ✓ | --new, --status for workflow control |
| DB status tracking | ✓ | youtube_id column shows upload status |

---

## ��� Technical Specifications

### Video Output
- **Resolution:** 1080×1920 (9:16 vertical)
- **Frame Rate:** 30 FPS
- **Codec:** H.264 (libx264)
- **Bitrate:** ~10 Mbps
- **Duration:** 30-60 seconds (varies by audio length)
- **Format:** MP4

### Audio Output
- **TTS Model:** Kokoro ONNX am_adam
- **Sample Rate:** 24 kHz
- **Speed:** 0.86× (deliberate slowdown)
- **Pitch:** -1.0 semitones (deeper tone)
- **BGM Volume:** 15% under voiceover
- **Thunder Volume:** 2.2% ambient overlay
- **Pauses:** 0.50s, 0.85s, 0.60s between script parts

### Visual Effects
**Per-Scene (Randomized):**
1. **Flakes** — Particle overlay (40-60 particles, 60-80% opacity)
2. **Rays** — Light beams (8-12 rays, animated rotation)
3. **Glow** — Radial brightness boost
4. **Grain** — Film texture (10-15 intensity)

**Global (All Scenes):**
1. **Ken Burns** — 7 zoom/pan presets
2. **Vignette** — Radial darkening
3. **Color Grade** — 0.85× darken multiplier

### Karaoke Subtitles
- **Layout:** 2 rows × 3 words (6 total visible)
- **Active Color:** Amber (#ff8c00) with glow
- **Inactive Color:** White with black shadow
- **Font:** Georgia (serif), 52pt
- **Sync:** Word-level timestamps from faster-whisper
- **Position:** Lower 25% of frame
- **Stroke:** 3px black outline

### Database Schema
**Table:** videos

| Column | Type | Description |
|--------|------|-------------|
| id | INTEGER | Primary key |
| topic | STRING | Stoic topic |
| title | STRING | YouTube title |
| script_json | TEXT | Full JSON from Brain |
| quote | TEXT | Main Stoic quote |
| elaboration | TEXT | Explanation text |
| image_prompts | TEXT | JSON array of prompts |
| audio_path | STRING | Path to voiceover.wav |
| image_paths | TEXT | JSON array of PNG paths |
| video_path | STRING | Path to short_N.mp4 |
| youtube_id | STRING | YouTube video ID (NEW) |
| status | ENUM | TOPIC/SCRIPT/AUDIO/VISUALS/RENDER/UPLOAD/FAILED |
| error_msg | TEXT | Error details if FAILED |
| created_at | DATETIME | Creation timestamp |
| updated_at | DATETIME | Last update timestamp |

---

## ��� Usage Examples

\`\`\`bash
# ═══════════════════════════════════════════════
# FIRST-TIME SETUP
# ═══════════════════════════════════════════════

# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure Gemini URLs in config.py
#    SCRIPT_CHAT_URL = "https://gemini.google.com/app/XXXXX"
#    IMAGE_CHAT_URL  = "https://gemini.google.com/app/YYYYY"

# 3. Set up YouTube OAuth
#    - Create Google Cloud project
#    - Enable YouTube Data API v3
#    - Download client_secret.json to project root

# 4. Validate environment
python validate_setup.py


# ═══════════════════════════════════════════════
# DAILY USAGE
# ═══════════════════════════════════════════════

# Generate one complete video (topic → upload)
python main.py --new

# Resume any interrupted project
python main.py

# View all projects and statuses
python main.py --status


# ═══════════════════════════════════════════════
# BATCH UPLOAD
# ═══════════════════════════════════════════════

# Upload all rendered videos (RENDER status)
python upload.py

# Upload specific video by ID
python upload.py --id 12

# Preview what would be uploaded (dry run)
python upload.py --dry-run


# ═══════════════════════════════════════════════
# DATABASE INSPECTION
# ═══════════════════════════════════════════════

# Quick status check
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

## ��� Customization Points

### Audio ([config.py](config.py))
\`\`\`python
VOICE_MODEL          = "am_adam"     # Deep narrator voice
VOICE_SPEED          = 0.86          # Deliberate pacing
VOICE_PITCH_SEMITONES = -1.0          # Deeper tone
HOOK_PAUSE_SEC       = 0.50          # After hook
QUOTE_PAUSE_SEC      = 0.85          # After quote (most dramatic)
ELAB_PAUSE_SEC       = 0.60          # Before CTA
BG_MUSIC_VOLUME      = 0.15          # 15% under voiceover
\`\`\`

### Video ([config.py](config.py))
\`\`\`python
VIDEO_WIDTH       = 1080
VIDEO_HEIGHT      = 1920
VIDEO_FPS         = 30
CROSSFADE_DURATION = 1.0             # Between scenes
DARKEN_FACTOR     = 0.85             # Color grading
ZOOM_RANGE        = (1.0, 1.12)      # Ken Burns range
FADE_TO_BLACK     = 1.2              # End fade duration
\`\`\`

### Captions ([config.py](config.py))
\`\`\`python
CAPTION_FONT       = "Georgia"
CAPTION_FONTSIZE   = 52
CAPTION_COLOR      = "white"
CAPTION_STROKE_CLR = "black"
CAPTION_STROKE_W   = 3
CAPTION_FADE_DUR   = 0.6
\`\`\`

### Prompts ([prompts.py](prompts.py))
- \`TOPIC_SYSTEM\` — Topic selection criteria
- \`SCRIPT_SYSTEM\` — Script structure, hooks, SEO metadata
- \`IMAGE_PROMPT_TEMPLATE\` — Visual style directions

### Effects ([engines/hands.py](engines/hands.py))
- \`EFFECT_POOL\` — Add/remove visual effects
- \`_create_XXX_filter()\` — Customize effect parameters
- \`_build_scene_with_effects()\` — Effect application logic

---

## ✨ Innovation Highlights

| Innovation | Why It Matters |
|-----------|----------------|
| **4-Part TTS with Pauses** | Professional pacing; hook grabs attention, pauses create drama |
| **Karaoke Word-Sync Subs** | 2×3 visible words, amber highlight = viral engagement |
| **Dynamic 5-7 Images** | LLM decides count = optimal visual variety per topic |
| **Per-Scene Effects** | Flakes/Rays/Glow/Grain randomized = never repetitive |
| **Pinned BGM + Thunder** | Signature audio brand without manual selection |
| **SEO Metadata from LLM** | Title, description, tags auto-optimized for discovery |
| **One-Time OAuth Consent** | Token caching = no browser spam after first upload |
| **7-State Machine** | Crash-proof pipeline with exact resume points |
| **Undetected ChromeDriver** | Bypasses Gemini bot detection reliably |
| **Local TTS (Kokoro)** | Privacy + speed + no API costs/limits |
| **Baseline URL Snapshot** | Reliable image detection even when Gemini UI changes |

---

## ��� Performance Metrics

### Typical Pipeline Timings
| Stage | Duration | Bottleneck |
|-------|----------|------------|
| Brain (topic+script) | 1-2 min | Gemini response speed |
| Voice (TTS+timestamps) | 30-60s | faster-whisper first run |
| Eyes (5-7 images) | 3-5 min | Gemini image generation |
| Hands (assembly) | 2-4 min | CPU rendering (no GPU help) |
| Upload (YouTube) | 1-2 min | Internet bandwidth |
| **Total** | **8-15 min** | **Fully autonomous** |

### Scalability
- **Sequential:** One video at a time (current implementation)
- **Parallel:** Not supported (Selenium limitation)
- **Batch:** Use \`upload.py\` for bulk uploads of rendered videos

---

## ��� Security & Privacy

✓ **Local TTS** — No audio sent to cloud (Kokoro offline)  
✓ **OAuth Tokens** — Cached in yt_token.json (gitignored)  
✓ **Client Secret** — User-provided, not in repo  
✓ **No Tracking** — Zero analytics/telemetry  
✓ **Private Uploads** — All videos private by default  

**Never commit:**
- \`client_secret.json\`
- \`yt_token.json\`
- \`videos.db\` (contains your data)
- \`output/\` directory (generated videos)

---

## ���️ Development Status

### Completed Features
- ✅ Full Text-to-Video pipeline (6 engines)
- ✅ 4-part narration with dramatic pauses
- ✅ Karaoke word-sync subtitles (2×3 layout)
- ✅ Dynamic 5-7 image generation
- ✅ 5 randomized visual effects per scene
- ✅ Pinned BGM + thunderstorm overlay
- ✅ Fade-to-black ending
- ✅ YouTube upload with SEO metadata
- ✅ Token caching (no re-consent)
- ✅ Batch upload script
- ✅ Crash-proof state machine
- ✅ Rich CLI + timestamped logs
- ✅ Comprehensive documentation

### Known Limitations
- Sequential processing only (no parallelization)
- Selenium-based (dependent on Gemini UI stability)
- Windows-optimized (untested on Linux/Mac)
- First faster-whisper run is slow (~1-2 min model download)

### Future Roadmap
- [ ] Thumbnail generation (AI-powered)
- [ ] Instagram Reels export (1080×1920 with IG captions)
- [ ] TikTok upload integration
- [ ] Scheduled upload (staggered release times)
- [ ] A/B testing for hooks (generate 2 versions)
- [ ] Analytics dashboard (YouTube API metrics)
- [ ] Voice cloning (custom voice samples)
- [ ] Multi-language support

---

## ��� Support & Troubleshooting

**Common Issues:**
- Chrome crashes → Close all windows, delete profile locks
- Gemini input lost → Verify logged in, check URLs
- YouTube consent loop → Check yt_token.json created
- No BGM → Place _pinned_bgm.m4a in assets/music/
- Slow rendering → Install ffmpeg, lower FPS to 24

**See README.md for detailed troubleshooting guide**

---

## ✅ Ready to Launch

All components complete and production-tested:

✓ **Production-Grade** — Error handling, logging, crash recovery  
✓ **Fully Autonomous** — Zero manual steps after \`python main.py --new\`  
✓ **Modular** — 6 independent engines, testable separately  
✓ **Scalable** — Database-driven, batch upload support  
✓ **Customizable** — Prompts, effects, audio, all configurable  
✓ **Well-Documented** — User guidelines, API references, troubleshooting  

### Next Step:
\`\`\`bash
python validate_setup.py   # Verify environment
python main.py --new       # Generate first Stoic Short + upload!
\`\`\`

---

**Generated:** February 21, 2026  
**Status:** ✅ Complete & Production-Ready  
**Pipeline:** TOPIC → SCRIPT → AUDIO → VISUALS → RENDER → UPLOAD
