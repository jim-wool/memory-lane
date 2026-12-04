---
inclusion: fileMatch
fileMatchPattern: "**/*.py"
---

# Python Conventions

## General

- Python 3.11+
- Use `pathlib.Path` over `os.path` for file operations
- Use f-strings for string formatting
- Keep functions small and single-purpose
- Write docstrings on all public functions and modules

## Database

- All database access goes through `database.py` — never open `memory_lane.db` directly elsewhere
- Always close connections after use
- Use parameterised queries — never string-format SQL values

## Error handling

- Catch specific exceptions, not bare `except:`
- Return `(result, None)` on success and `(None, error_message)` on failure for functions that can fail
- Never let FFmpeg or TTS errors crash the app — always surface a readable message to the user

## Streamlit

- Use `st.session_state` for state that must persist across reruns
- Call `st.rerun()` after any database write that should update the UI
- Use `st.error()` / `st.warning()` / `st.success()` for user feedback, never `print()`

## File paths

- All uploaded photos go to `data/photos/`
- All audio files go to `data/audio/`
- All generated videos go to `data/videos/`
- Use `utils/helpers.py` path constants (`PHOTOS_DIR`, `AUDIO_DIR`, `VIDEOS_DIR`)
- Never hardcode absolute paths

## Virtual environment

- All dependencies are installed in `.venv/`
- Never install packages globally
- Run the app with `.venv\Scripts\activate` then `streamlit run app.py`
