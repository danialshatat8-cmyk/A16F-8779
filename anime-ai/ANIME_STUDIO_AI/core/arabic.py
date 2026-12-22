"""Display-only Arabic shaping. Never use it on stored or submitted text."""
try:
    from arabic_reshaper import reshape
    from bidi.algorithm import get_display
except ImportError:  # desktop without the libraries: leave text unchanged
    reshape = get_display = None

def shape(text) -> str:
    text = str(text)
    if reshape is None:
        return text
    return "\n".join(get_display(reshape(line)) for line in text.split("\n"))
