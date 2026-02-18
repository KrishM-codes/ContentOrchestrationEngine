# START HERE — YTAutomation Index

Welcome! This is your entry point to the complete Stoic Shorts automation system.

## 📖 Documentation

**Start with one of these:**

1. **[COMPLETE.txt](COMPLETE.txt)** ← **START HERE**
   - Full build summary
   - All features at a glance
   - Status & readiness checklist

2. **[QUICKSTART.txt](QUICKSTART.txt)**
   - Quick reference card
   - Terminal commands
   - 5-minute setup

3. **[README.md](README.md)**
   - Comprehensive guide (~2000 lines)
   - Architecture details
   - Troubleshooting section

4. **[BUILD_STATUS.md](BUILD_STATUS.md)**
   - Project structure tree
   - Feature matrix
   - Innovation highlights

## 🚀 Quick Commands

```bash
# Validate setup
python validate_setup.py

# Generate one video (full pipeline)
python main.py

# Generate 5 videos in batch
python batch.py 5

# View all projects
python main.py --status
```

## 📁 Project Structure

```
YTAutomation/
├── main.py              ← CLI entry point
├── batch.py             ← Batch processor
├── config.py            ← Settings
├── database.py          ← State machine
├── prompts.py           ← Gemini prompts
├── engines/             ← 5 modular engines
│   ├── brain.py         (topic + script)
│   ├── voice.py         (audio)
│   ├── eyes.py          (images)
│   ├── hands.py         (video assembly)
│   └── browser.py       (shared Selenium)
└── validate_setup.py    ← Pre-flight checks
```

## ⚙️ The 5 Engines

| Engine | What | Output |
|--------|------|--------|
| 🧠 Brain | Topic + Script (Gemini) | JSON: quote, elaboration, image prompts |
| 🎤 Voice | Voiceover (Kokoro TTS) | voiceover.wav (cinematic tape-slow effect) |
| 👁️ Eyes | Images (Gemini downloader) | scene_1.png, scene_2.png, scene_3.png |
| 🎬 Hands | Video Assembly (MoviePy) | short_1.mp4 (1080×1920, 6 effects) |
| 📋 Manager | Orchestration (CLI) | State machine, logging |

## 🎨 Visual Effects

The final video has 6 stacked effects for a cinematic Stoic aesthetic:
- Ken Burns zoom (randomised directions)
- Drift pan (gentle camera movement)
- Vignette (dark edges)
- Film grain (vintage texture)
- Breathe pulsation (heartbeat effect)
- Burnt-in captions with fade-in/out

## 💾 Output

Each project creates:
```
output/video_1/
├── voiceover.wav           ← Audio
├── images/
│   ├── scene_1.png
│   ├── scene_2.png
│   └── scene_3.png
└── short_1.mp4             ← FINAL YOUTUBE SHORT
```

## ⚡ 30-Second Setup

1. Install: `pip install -r requirements.txt`
2. Configure: Edit `config.py` with your Gemini URLs
3. Validate: `python validate_setup.py`
4. Run: `python main.py`

Output: `output/video_1/short_1.mp4` ready to upload!

## 📊 Database

SQLite table `videos` tracks state:
```
id, topic, title, quote, elaboration, 
image_prompts, audio_path, image_paths, 
video_path, status (TOPIC/SCRIPT/AUDIO/VISUALS/RENDER/FAILED)
```

Crash-proof: resumes automatically on next run.

## 🔍 Next Steps

Pick ONE:

- **I want to get started**: Read [QUICKSTART.txt](QUICKSTART.txt)
- **I want details**: Read [README.md](README.md)
- **I want a summary**: Read [COMPLETE.txt](COMPLETE.txt)
- **I want structure**: Read [BUILD_STATUS.md](BUILD_STATUS.md)
- **I'm ready**: Run `python validate_setup.py` then `python main.py`

## 🆘 Troubleshooting

All issues covered in [README.md](README.md) section "Troubleshooting"

Common:
- Chrome crash → Close Chrome, run validation
- Gemini input not found → Manually verify Gemini URL works
- Kokoro not loading → `pip install kokoro-onnx -U`
- MoviePy hangs → Install ffmpeg

Run `python validate_setup.py` to diagnose.

---

**Status:** ✅ Complete & Production-Ready

**Time to first video:** ~6 minutes

**Generated:** February 18, 2026
