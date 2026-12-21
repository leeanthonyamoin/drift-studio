"""The copy-paste snippet that puts the chat widget on another website."""

from html import escape


def snippet(base_url: str) -> str:
    base = base_url.rstrip("/")
    src = escape(f"{base}/static/widget/drift-chat.js", quote=True)
    api = escape(base, quote=True)
    return f'<script type="module" src="{src}" data-api="{api}"></script>'
