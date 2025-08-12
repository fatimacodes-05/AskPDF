from markupsafe import Markup
import re

def boldify(text):
    # Convert **text** to bold HTML
    text = re.sub(r'\*\*(.*?)\*\*', r'<strong>\1</strong>', text)

    # Convert <br>, <br/>, <br /> (case-insensitive) to newline
    text = re.sub(r'<br\s*/?>', '\n', text, flags=re.IGNORECASE)

    # Optionally: Convert numbered points like "1.", "2." into new lines before them
    text = re.sub(r'(?<!^)\s*(\d+\.)', r'\n\1', text)

    return Markup(text)
