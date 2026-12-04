"""Shared path management, validation, date parsing, and media helper utilities.

Design note (Kiro): all file paths are stored relative to BASE_DIR in SQLite so
the project folder can be moved without breaking the database. safe_delete_file
guards every deletion with a Path.relative_to() check to prevent out-of-tree
file removal.
"""

from __future__ import annotations

import datetime
import io
import os
import re
import shutil
import subprocess
import uuid
import wave
from pathlib import Path
from typing import Optional

from PIL import Image, ImageFont, ImageOps, UnidentifiedImageError

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "memory_lane.db"
PHOTOS_DIR = DATA_DIR / "photos"
AUDIO_DIR = DATA_DIR / "audio"
VIDEOS_DIR = DATA_DIR / "videos"

SUPPORTED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
SUPPORTED_AUDIO_EXTENSIONS = {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".aac"}

MONTH_MAP = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

SEASON_OR_MODIFIER_MONTH = {
    "winter": 1,
    "early": 2,
    "spring": 4,
    "mid": 6,
    "summer": 7,
    "autumn": 10,
    "fall": 10,
    "late": 11,
}


def ensure_directories() -> None:
    """Create all required local data directories if they do not exist."""
    for directory in (DATA_DIR, PHOTOS_DIR, AUDIO_DIR, VIDEOS_DIR):
        directory.mkdir(parents=True, exist_ok=True)


def to_relative_data_path(path: Path) -> str:
    """Store paths relative to project root when possible for portability."""
    resolved = path.resolve()
    try:
        return resolved.relative_to(BASE_DIR.resolve()).as_posix()
    except ValueError:
        return str(resolved)


def resolve_local_path(path_str: Optional[str]) -> Optional[Path]:
    """Resolve a stored relative or absolute local file path."""
    if not path_str or not str(path_str).strip():
        return None
    candidate = Path(path_str)
    if not candidate.is_absolute():
        candidate = BASE_DIR / candidate
    return candidate.resolve()


def file_exists_nonempty(path_str: Optional[str]) -> bool:
    """Return True if path_str points to an existing, non-empty local file."""
    resolved = resolve_local_path(path_str)
    if resolved is None:
        return False
    try:
        return resolved.is_file() and resolved.stat().st_size > 0
    except OSError:
        return False


def sanitize_slug(text: str, max_len: int = 32) -> str:
    """Convert arbitrary user text into a safe lowercase filename slug."""
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", (text or "").strip().lower()).strip("_")
    return (cleaned[:max_len] or "item").strip("_")


def safe_delete_file(path_str: Optional[str], allowed_dir: Path) -> bool:
    """Delete a file only if it resides strictly inside allowed_dir."""
    resolved = resolve_local_path(path_str)
    if resolved is None:
        return False
    allowed_resolved = allowed_dir.resolve()
    try:
        resolved.relative_to(allowed_resolved)
    except ValueError:
        return False
    try:
        if resolved.is_file():
            resolved.unlink()
            return True
    except OSError:
        return False
    return False


def parse_historical_date(raw_value: Optional[str], allow_empty: bool = True) -> dict:
    """
    Parse exact or approximate historical dates into chronological sort metadata.

    Supported formats include:
    - Exact dates: '1954-06-12', '1954/06/12', '06/12/1954', 'June 12, 1954', '12 June 1954'
    - Month & year: '1954-06', 'June 1954', 'Oct 1972'
    - Approximate / seasonal / decade: '1954', 'c. 1954', 'circa 1948', '~1960',
      'Summer 1962', 'Early 1970s', '1960s'

    Returns a dictionary:
      {
        "valid": bool,
        "display": str,
        "sort_key": str,
        "year": Optional[int],
        "is_approximate": bool,
        "error": Optional[str],
      }
    """
    text = (raw_value or "").strip()
    if not text:
        if allow_empty:
            return {
                "valid": True,
                "display": "Date unknown",
                "raw": "",
                "sort_key": "9999-99-99",
                "year": None,
                "is_approximate": True,
                "error": None,
            }
        return {
            "valid": False,
            "display": "",
            "raw": "",
            "sort_key": "9999-99-99",
            "year": None,
            "is_approximate": True,
            "error": "Please enter a date or approximate year (for example, '1952-05-14' or 'c. 1952').",
        }

    max_year = datetime.date.today().year + 1
    min_year = 1700

    def _valid_year(y: int) -> bool:
        return min_year <= y <= max_year

    # 1. ISO YYYY-MM-DD or YYYY/MM/DD
    m_iso = re.fullmatch(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", text)
    if m_iso:
        year, month, day = int(m_iso.group(1)), int(m_iso.group(2)), int(m_iso.group(3))
        if not _valid_year(year):
            return _invalid_date_result(text, f"Year {year} must be between {min_year} and {max_year}.")
        try:
            dt = datetime.date(year, month, day)
        except ValueError:
            return _invalid_date_result(
                text,
                f"'{text}' is not a valid calendar date. Check the month (1-12) and day.",
            )
        return {
            "valid": True,
            "display": dt.strftime("%B %d, %Y").replace(" 0", " "),
            "raw": text,
            "sort_key": dt.strftime("%Y-%m-%d"),
            "year": year,
            "is_approximate": False,
            "error": None,
        }

    # 2. MM/DD/YYYY
    m_us = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", text)
    if m_us:
        month, day, year = int(m_us.group(1)), int(m_us.group(2)), int(m_us.group(3))
        if not _valid_year(year):
            return _invalid_date_result(text, f"Year {year} must be between {min_year} and {max_year}.")
        try:
            dt = datetime.date(year, month, day)
        except ValueError:
            return _invalid_date_result(
                text,
                f"'{text}' is not a valid MM/DD/YYYY calendar date.",
            )
        return {
            "valid": True,
            "display": dt.strftime("%B %d, %Y").replace(" 0", " "),
            "raw": text,
            "sort_key": dt.strftime("%Y-%m-%d"),
            "year": year,
            "is_approximate": False,
            "error": None,
        }

    # 3. YYYY-MM or YYYY/MM
    m_ym = re.fullmatch(r"(\d{4})[-/.](\d{1,2})", text)
    if m_ym:
        year, month = int(m_ym.group(1)), int(m_ym.group(2))
        if not _valid_year(year):
            return _invalid_date_result(text, f"Year {year} must be between {min_year} and {max_year}.")
        if not (1 <= month <= 12):
            return _invalid_date_result(text, f"Month {month} must be between 1 and 12.")
        month_name = datetime.date(year, month, 1).strftime("%B %Y")
        return {
            "valid": True,
            "display": month_name,
            "raw": text,
            "sort_key": f"{year:04d}-{month:02d}-15",
            "year": year,
            "is_approximate": True,
            "error": None,
        }

    # 4. Month DD, YYYY (e.g. "May 14, 1948") or DD Month YYYY (e.g. "14 May 1948")
    m_mdy = re.fullmatch(r"([A-Za-z]+)\.?\s+(\d{1,2}),?\s+(\d{4})", text)
    if m_mdy and m_mdy.group(1).lower() in MONTH_MAP:
        month = MONTH_MAP[m_mdy.group(1).lower()]
        day, year = int(m_mdy.group(2)), int(m_mdy.group(3))
        if not _valid_year(year):
            return _invalid_date_result(text, f"Year {year} must be between {min_year} and {max_year}.")
        try:
            dt = datetime.date(year, month, day)
        except ValueError:
            return _invalid_date_result(text, f"'{text}' is not a valid calendar date.")
        return {
            "valid": True,
            "display": dt.strftime("%B %d, %Y").replace(" 0", " "),
            "raw": text,
            "sort_key": dt.strftime("%Y-%m-%d"),
            "year": year,
            "is_approximate": False,
            "error": None,
        }

    m_dmy = re.fullmatch(r"(\d{1,2})\s+([A-Za-z]+)\.?,?\s+(\d{4})", text)
    if m_dmy and m_dmy.group(2).lower() in MONTH_MAP:
        day = int(m_dmy.group(1))
        month = MONTH_MAP[m_dmy.group(2).lower()]
        year = int(m_dmy.group(3))
        if not _valid_year(year):
            return _invalid_date_result(text, f"Year {year} must be between {min_year} and {max_year}.")
        try:
            dt = datetime.date(year, month, day)
        except ValueError:
            return _invalid_date_result(text, f"'{text}' is not a valid calendar date.")
        return {
            "valid": True,
            "display": dt.strftime("%B %d, %Y").replace(" 0", " "),
            "raw": text,
            "sort_key": dt.strftime("%Y-%m-%d"),
            "year": year,
            "is_approximate": False,
            "error": None,
        }

    # 5. Month YYYY (e.g. "June 1962")
    m_my = re.fullmatch(r"([A-Za-z]+)\.?,?\s+(\d{4})", text)
    if m_my and m_my.group(1).lower() in MONTH_MAP:
        month = MONTH_MAP[m_my.group(1).lower()]
        year = int(m_my.group(2))
        if not _valid_year(year):
            return _invalid_date_result(text, f"Year {year} must be between {min_year} and {max_year}.")
        month_name = datetime.date(year, month, 1).strftime("%B %Y")
        return {
            "valid": True,
            "display": month_name,
            "raw": text,
            "sort_key": f"{year:04d}-{month:02d}-15",
            "year": year,
            "is_approximate": True,
            "error": None,
        }

    # 6. Seasonal or modifier + year/decade (e.g. "Summer 1962", "Early 1950s", "Late 1974")
    m_season = re.fullmatch(
        r"(spring|summer|autumn|fall|winter|early|mid|late)[\s\-]+(?:of\s+)?(\d{4})(s?)",
        text,
        flags=re.IGNORECASE,
    )
    if m_season:
        mod = m_season.group(1).lower()
        year = int(m_season.group(2))
        is_decade = bool(m_season.group(3))
        if not _valid_year(year):
            return _invalid_date_result(text, f"Year {year} must be between {min_year} and {max_year}.")
        if is_decade:
            offset = {"early": 1, "mid": 5, "late": 8}.get(mod, 5)
            sort_year = min(year + offset, max_year)
            sort_month = 6
        else:
            sort_year = year
            sort_month = SEASON_OR_MODIFIER_MONTH.get(mod, 6)
        display_label = f"{mod.capitalize()} {year}{'s' if is_decade else ''}"
        return {
            "valid": True,
            "display": display_label,
            "raw": text,
            "sort_key": f"{sort_year:04d}-{sort_month:02d}-15",
            "year": year,
            "is_approximate": True,
            "error": None,
        }

    # 7. Exact or approximate year / decade: '1954', 'c. 1954', 'circa 1954', '~1954', 'about 1954', '1950s'
    m_year = re.fullmatch(
        r"(c\.?|ca\.?|circa|approx\.?|approximately|about|around|~)?\s*(\d{4})(s?)\??",
        text,
        flags=re.IGNORECASE,
    )
    if m_year:
        prefix = m_year.group(1)
        year = int(m_year.group(2))
        is_decade = bool(m_year.group(3))
        if not _valid_year(year):
            return _invalid_date_result(text, f"Year {year} must be between {min_year} and {max_year}.")
        has_approx_marker = bool(prefix) or is_decade or text.endswith("?")
        if is_decade:
            display = f"{'c. ' if prefix else ''}{year}s"
            sort_key = f"{min(year + 5, max_year):04d}-06-15"
        elif prefix or text.endswith("?"):
            display = f"c. {year}"
            sort_key = f"{year:04d}-06-15"
        else:
            display = str(year)
            sort_key = f"{year:04d}-06-15"
        return {
            "valid": True,
            "display": display,
            "raw": text,
            "sort_key": sort_key,
            "year": year,
            "is_approximate": True if (has_approx_marker or len(text) == 4) else False,
            "error": None,
        }

    return _invalid_date_result(
        text,
        f"Could not recognize date '{text}'. Use formats like '1954-06-12', 'May 1954', 'Summer 1962', 'c. 1948', or '1960s'.",
    )


def _invalid_date_result(raw_text: str, message: str) -> dict:
    return {
        "valid": False,
        "display": raw_text,
        "raw": raw_text,
        "sort_key": "9999-99-99",
        "year": None,
        "is_approximate": True,
        "error": message,
    }


def validate_and_save_photo(file_bytes: bytes, original_filename: str, profile_id: int) -> tuple[bool, str]:
    """
    Validate an uploaded image using Pillow, normalize EXIF orientation,
    and save locally in data/photos/ without overwriting existing files.

    Returns (success, relative_path_or_error_message).
    """
    ensure_directories()
    if not file_bytes:
        return False, "The uploaded photograph file is empty."

    ext = Path(original_filename or "").suffix.lower()
    if ext not in SUPPORTED_IMAGE_EXTENSIONS:
        supported_list = ", ".join(sorted(SUPPORTED_IMAGE_EXTENSIONS))
        return False, f"Unsupported image format '{ext or 'unknown'}'. Supported formats: {supported_list}."

    try:
        with Image.open(io.BytesIO(file_bytes)) as verify_img:
            verify_img.verify()

        with Image.open(io.BytesIO(file_bytes)) as img:
            transposed = ImageOps.exif_transpose(img)
            width, height = transposed.size
            if width < 32 or height < 32:
                return False, "Image dimensions are too small (minimum 32x32 pixels)."

            unique_id = uuid.uuid4().hex[:10]
            stem = sanitize_slug(Path(original_filename).stem, max_len=24)
            # Save JPEG/PNG/WebP cleanly while preserving quality
            save_ext = ".png" if ext in {".png", ".bmp", ".tif", ".tiff"} else ".jpg"
            dest_path = PHOTOS_DIR / f"profile_{profile_id}_{stem}_{unique_id}{save_ext}"

            if save_ext == ".jpg":
                rgb_img = transposed.convert("RGB")
                rgb_img.save(dest_path, format="JPEG", quality=94)
            else:
                transposed.save(dest_path, format="PNG")

            return True, to_relative_data_path(dest_path)
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        return False, f"Could not read image '{original_filename}': file appears corrupted or unsupported ({exc})."


def validate_and_save_audio(file_bytes: bytes, original_filename: str, prefix: str = "audio") -> tuple[bool, str]:
    """
    Validate and save an uploaded audio file (narration or background music)
    into data/audio/.

    Returns (success, relative_path_or_error_message).
    """
    ensure_directories()
    if not file_bytes:
        return False, "The uploaded audio file is empty."

    ext = Path(original_filename or "").suffix.lower()
    if ext not in SUPPORTED_AUDIO_EXTENSIONS:
        supported_list = ", ".join(sorted(SUPPORTED_AUDIO_EXTENSIONS))
        return False, f"Unsupported audio format '{ext or 'unknown'}'. Supported formats: {supported_list}."

    unique_id = uuid.uuid4().hex[:10]
    stem = sanitize_slug(Path(original_filename).stem, max_len=24)
    dest_path = AUDIO_DIR / f"{sanitize_slug(prefix, 12)}_{stem}_{unique_id}{ext}"

    try:
        dest_path.write_bytes(file_bytes)
    except OSError as exc:
        return False, f"Failed to save audio file locally: {exc}"

    return True, to_relative_data_path(dest_path)


def check_ffmpeg_available() -> tuple[bool, str]:
    """Verify whether FFmpeg is installed and executable on PATH."""
    ffmpeg_bin = shutil.which("ffmpeg")
    if not ffmpeg_bin:
        return (
            False,
            "FFmpeg is not installed or not found on your system PATH. "
            "Please install FFmpeg (see README.md for Windows, macOS, and Linux instructions) "
            "and restart Memory Lane.",
        )
    try:
        proc = subprocess.run(
            [ffmpeg_bin, "-version"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        if proc.returncode == 0:
            first_line = (proc.stdout or "").splitlines()[0] if proc.stdout else "FFmpeg available"
            return True, first_line
        return False, "FFmpeg was found on PATH, but returned an unexpected error when checked."
    except OSError as exc:
        return False, f"Unable to execute FFmpeg: {exc}"
    except subprocess.TimeoutExpired:
        return False, "FFmpeg check timed out."


def get_media_duration(path_str: Optional[str]) -> float:
    """Determine audio or video duration in seconds safely, returning 0.0 on failure."""
    resolved = resolve_local_path(path_str)
    if resolved is None or not resolved.is_file():
        return 0.0

    if resolved.suffix.lower() == ".wav":
        try:
            with wave.open(str(resolved), "rb") as wf:
                frames = wf.getnframes()
                rate = wf.getframerate()
                if rate > 0:
                    return max(0.0, frames / float(rate))
        except (wave.Error, EOFError, OSError):
            pass

    ffprobe_bin = shutil.which("ffprobe")
    if ffprobe_bin:
        try:
            proc = subprocess.run(
                [
                    ffprobe_bin,
                    "-v", "error",
                    "-show_entries", "format=duration",
                    "-of", "default=noprint_wrappers=1:nokey=1",
                    str(resolved),
                ],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                return max(0.0, float(proc.stdout.strip()))
        except (ValueError, OSError, subprocess.TimeoutExpired):
            pass

    ffmpeg_bin = shutil.which("ffmpeg")
    if ffmpeg_bin:
        try:
            proc = subprocess.run(
                [ffmpeg_bin, "-i", str(resolved)],
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            )
            match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr or "")
            if match:
                hours = int(match.group(1))
                minutes = int(match.group(2))
                seconds = float(match.group(3))
                return hours * 3600 + minutes * 60 + seconds
        except (ValueError, OSError, subprocess.TimeoutExpired):
            pass

    return 0.0


def load_font(size: int, serif: bool = True, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load an elegant system TrueType font with safe cross-platform fallbacks."""
    serif_regular = [
        "/usr/share/fonts/truetype/liberation2/LiberationSerif-Regular.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        "/System/Library/Fonts/Supplemental/Georgia.ttf",
        "/System/Library/Fonts/Supplemental/Baskerville.ttc",
        "/System/Library/Fonts/Times.ttc",
        "C:/Windows/Fonts/georgia.ttf",
        "C:/Windows/Fonts/times.ttf",
    ]
    serif_bold = [
        "/usr/share/fonts/truetype/liberation2/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
        "C:/Windows/Fonts/georgiab.ttf",
        "C:/Windows/Fonts/timesbd.ttf",
    ]
    sans_regular = [
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arial.ttf",
    ]
    sans_bold = [
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
    ]

    if serif:
        candidates = (serif_bold + serif_regular) if bold else (serif_regular + sans_regular)
    else:
        candidates = (sans_bold + sans_regular) if bold else (sans_regular + serif_regular)

    for font_path in candidates:
        if os.path.isfile(font_path):
            try:
                return ImageFont.truetype(font_path, size=size)
            except OSError:
                continue

    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()
