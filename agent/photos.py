"""Photos posted with a message (a receipt, usually): read once, turned into a line of text for the agent.

The agent never sees the image itself. One separate model call (thinking off, ~3 s) reads it, and the turn gets a
`photo:` line such as "receipt from Joe's: total $217.81 (subtotal $171.50, tax $15.44, tip $30.87)". The history
stays plain text, so a later "split that receipt with everyone" still works after the image is gone.
"""

import base64
import json
import logging
import re
import urllib.request

from agent import config

log = logging.getLogger(__name__)
MAX_BYTES = 8 * 1024 * 1024
READ_PROMPT = """Read this photo from a group trip chat. Reply with JSON only, no prose:
{"is_receipt": true|false,
 "merchant": "name on the receipt or null",
 "currency": "3-letter code, USD unless the receipt clearly shows another",
 "total": number (the final amount paid, including tax and tip),
 "subtotal": number or null, "tax": number or null, "tip": number or null,
 "date": "YYYY-MM-DD or null",
 "items": [{"name": "...", "qty": number, "amount": number}],
 "what_it_shows": "if it's not a receipt: a few words on what the photo shows"}
Amounts are plain numbers in the receipt's currency (217.81, not "$217.81"). If the tip line is blank or handwritten
and unreadable, use null and don't guess. If a total is unreadable, set "total" to null."""


def _fetch(url: str) -> str:
    """The image as a data URL. Fetched here rather than handed to the model by link, so it works for any host the
    bot can reach. GroupMe's image service gives a 960px copy with a .large suffix, plenty for a receipt."""
    candidates = [url + ".large", url] if "i.groupme.com" in url else [url]
    for candidate in candidates:
        try:
            with urllib.request.urlopen(candidate, timeout=15) as resp:
                data = resp.read(MAX_BYTES + 1)
                kind = resp.headers.get_content_type() or "image/jpeg"
        except Exception:
            continue
        if len(data) > MAX_BYTES or not kind.startswith("image/"):
            continue
        return f"data:{kind};base64," + base64.b64encode(data).decode()
    raise ValueError(f"couldn't download the photo at {url}")


def _money(x, currency: str) -> str | None:
    if not isinstance(x, (int, float)):
        return None
    return f"${x:,.2f}" if currency == "USD" else f"{currency} {x:,.2f}"


def describe(data: dict) -> str:
    """The `photo:` line the agent reads."""
    if not data.get("is_receipt"):
        return f"not a receipt ({data.get('what_it_shows') or 'a photo'})"
    cur = (data.get("currency") or "USD").upper()
    total = _money(data.get("total"), cur)
    if total is None:
        return "a receipt, but the total couldn't be read: ask for the amount"
    parts = [f"{k} {_money(data.get(k), cur)}" for k in ("subtotal", "tax", "tip") if _money(data.get(k), cur)]
    line = f"receipt from {data.get('merchant') or 'an unnamed place'}: total {total}"
    if parts:
        line += f" ({', '.join(parts)})"
    if data.get("date"):
        line += f", dated {data['date']}"
    items = [i for i in data.get("items") or [] if isinstance(i, dict) and i.get("name")]
    if items:
        line += "; items: " + "; ".join(
            f"{i.get('qty') or 1}× {i['name']} {_money(i.get('amount'), cur) or ''}".rstrip() for i in items[:20])
    return line


def read_photo(client, url: str, model: str = config.MODEL) -> str:
    """One photo -> one line of text. Never raises: a photo that can't be read says so, and the agent asks."""
    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": [{"type": "image_url", "image_url": {"url": _fetch(url)}},
                                                   {"type": "text", "text": READ_PROMPT}]}],
            extra_body={"enable_thinking": False},
        )
        text = resp.choices[0].message.content or ""
        match = re.search(r"\{.*\}", text, re.S)
        return describe(json.loads(match.group(0) if match else text))
    except Exception:
        log.exception("Couldn't read photo %s", url)
        return "a photo that couldn't be read: ask what it was for"
