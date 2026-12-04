---
inclusion: always
---

# Memory Lane — Project Overview

**Memory Lane** is a local-first Python application that helps families preserve the stories of deceased or elderly relatives by transforming photographs and personal memories into chronological biographies and cinematic memorial films.

## Stack

- Python 3.11+
- Streamlit — local web UI (`streamlit run app.py`)
- SQLite — local database (`data/memory_lane.db`)
- Pillow — image processing
- FFmpeg — video generation and photo animation (must be on system PATH)
- pyttsx3 — offline text-to-speech

## Project structure

```
memory_lane/
├── app.py           — Streamlit UI, all pages
├── database.py      — SQLite layer (all DB access goes here)
├── timeline.py      — Chronological sorting
├── biography.py     — Template-based biography generation
├── animation.py     — Ken Burns photo animation (Pillow + FFmpeg)
├── narration.py     — Offline TTS (pyttsx3)
├── video_creator.py — Memory film assembly (FFmpeg)
├── requirements.txt
├── data/
│   ├── memory_lane.db
│   ├── photos/
│   ├── audio/
│   └── videos/
└── utils/
    └── helpers.py
```

## Three core features

1. **Reconstruct a Life** — family member profiles, photo uploads, timeline, biography generation
2. **Bring Memories to Life** — cinematic photo animation (zoom in, zoom out, pan)
3. **Create a Memory Film** — full film assembly with narration and background music

## Absolute rules

- Never use paid APIs, cloud services, or external AI APIs
- Never transmit user photos or family data anywhere
- Never install packages globally — always use the `.venv` virtual environment
- Never overwrite original uploaded photographs
- Never crash — handle all errors gracefully with user-friendly messages
- Do not add features outside the three core functionalities
