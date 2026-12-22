"""One script.json, several videos: which languages and shapes it asks for, and its values for one of them.

Any value in script.json can be written once per language or per format:

    "text": {"en": "Hello!", "pt": "Oi!"}
    "src": {"vertical": "phone.mp4", "default": "desktop.mp4"}
"""
import sys

FORMATS = ("vertical", "square", "wide")
# language -> (Kokoro code, default voice)
KOKORO = {
    "en": ("a", "af_heart"), "en-us": ("a", "af_heart"), "en-gb": ("b", "bf_emma"),
    "pt": ("p", "pf_dora"), "pt-br": ("p", "pf_dora"), "es": ("e", "ef_dora"),
    "fr": ("f", "ff_siwis"), "it": ("i", "if_sara"), "hi": ("h", "hf_alpha"),
}


def listed(value):
    """A list from ["en", "pt"], "en" or "en,pt", in order and without repeats."""
    items = value.split(",") if isinstance(value, str) else value
    return list(dict.fromkeys(v.strip().lower() for v in items if v.strip()))


def languages(script, only=None):
    have = listed(script.get("lang", "en"))
    want = listed(only) if only else have
    for lang in want:
        if lang not in have:
            sys.exit(f'error: script.json is not written in {lang!r}. Its "lang" is: {", ".join(have)}')
    return want


def formats(script, only=None):
    want = listed(only or script.get("format", "vertical"))
    for shape in want:
        if shape not in FORMATS:
            sys.exit(f"error: unknown format {shape!r}. Use {', '.join(FORMATS)}.")
    return want


def resolve(script, lang, shape="vertical"):
    """The script as it reads for one language and one format."""
    tongues = {*listed(script.get("lang", "en")), *KOKORO}

    def pick(value, where):
        if isinstance(value, list):
            return [pick(v, f"{where}[{i + 1}]") for i, v in enumerate(value)]
        if not isinstance(value, dict):
            return value
        keys = set(value) - {"default"}
        for wanted, known in ((lang, tongues), (shape, set(FORMATS))):
            if keys and keys <= known:
                for key in (wanted, wanted.split("-")[0], "default"):
                    if key in value:
                        return pick(value[key], where)
                sys.exit(f"error: {where} has no {wanted!r} version, only {', '.join(value)}")
        return {k: pick(v, f"{where}.{k}" if where else k) for k, v in value.items()}

    fixed = {k: v for k, v in script.items() if k not in ("lang", "format")}
    return {**pick(fixed, ""), "lang": lang, "format": shape}


def video_name(folder, script, lang, shape):
    """my-video.mp4, with the language when there are several and the format when it is not vertical."""
    parts = [folder] + [lang] * (len(listed(script.get("lang", "en"))) > 1) + [shape] * (shape != "vertical")
    return ".".join(parts) + ".mp4"
