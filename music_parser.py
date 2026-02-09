import json


ENCODINGS = ["utf-8", "utf-8-sig", "gbk", "utf-16", "utf-16-le", "utf-16-be"]


def _read_text(path):
    last_err = None
    for enc in ENCODINGS:
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read()
        except Exception as e:
            last_err = e
    raise ValueError(f"Load failed: {last_err}")


def load_song_file(path):
    """Load song file (JSON content) from .json or .txt."""
    text = _read_text(path)
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"Parse failed: TXT content is not valid JSON: {e}") from e


def load_json(path):
    """Backward compatible alias."""
    return load_song_file(path)


def extract_metadata(data):
    """Extract song metadata fields from various JSON layouts."""
    meta = {}
    if isinstance(data, dict):
        meta = data
    elif isinstance(data, list) and data:
        if isinstance(data[0], dict):
            meta = data[0]
        else:
            for item in data:
                if isinstance(item, dict) and (
                    "songName" in item or "name" in item
                ):
                    meta = item
                    break

    name = meta.get("songName") or meta.get("name") or ""
    author = meta.get("author") or ""
    transcribed = meta.get("transcribedBy") or meta.get("transcriber") or ""
    return {
        "name": name,
        "author": author,
        "transcribed": transcribed,
    }


def extract_song_notes(data):
    """Return (song_notes, bpm). Raise if the format is invalid."""
    if isinstance(data, list) and data and isinstance(data[0], dict):
        if "songNotes" in data[0]:
            return data[0]["songNotes"], data[0].get("bpm", 120)
    raise ValueError("Invalid chart format: missing songNotes")


def get_bpm(data, default=120):
    if isinstance(data, list) and data and isinstance(data[0], dict):
        return data[0].get("bpm", default)
    if isinstance(data, dict):
        return data.get("bpm", default)
    return default
