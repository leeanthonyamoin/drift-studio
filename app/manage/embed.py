"""The copy-paste snippet that puts the chat widget on another website.

The frontend serves the script; the widget sends messages to this backend.
"""

from html import escape


def snippet(script_url: str, api_base: str) -> str:
    src = escape(script_url, quote=True)
    api = escape(api_base.rstrip("/"), quote=True)
    return f'<script type="module" src="{src}" data-api="{api}"></script>'
