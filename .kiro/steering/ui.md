---
inclusion: fileMatch
fileMatchPattern: "**/app.py"
---

# UI & Design Conventions

## Visual identity

- Dark charcoal background (`#1a1814`)
- Gold / warm beige accents (`#c8a96e`)
- Fonts: Playfair Display (headings), Lato (body)
- Rounded photo cards with subtle borders
- Gold horizontal dividers between sections

## Navigation

Four pages in this exact order:
1. 🏠 Home
2. 👤 Reconstruct a Life
3. 🎞 Bring Memories to Life
4. 🎬 Create a Memory Film

## Streamlit rules

- Use `st.tabs()` within pages to avoid long scrolling sections
- Use `st.expander()` for individual photo management
- Use `st.form()` for all data entry to prevent partial submissions
- Show `st.spinner()` during any operation that takes more than a second
- Show a progress bar during video rendering
- Always show a preview and download button after generating a video

## Tone

The app is for grieving or elderly families. Keep all UI copy warm, respectful, and simple. Avoid technical jargon in labels and messages.
