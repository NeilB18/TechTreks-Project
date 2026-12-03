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
READ_PROMPT = """Read this photo from a group trip chat. Reply with one line of compact JSON (no spaces, no code fence):
{"is_receipt":bool,"merchant":str|null,"currency":"3-letter code, USD unless the receipt clearly shows another",
"total":number|null,"subtotal":number|null,"tax":number|null,"tip":number|null,"date":"YYYY-MM-DD"|null,
"items":[[name,qty,amount],...],"what_it_shows":str}
- total: the final amount paid, tax and tip included. Amounts are plain numbers in the receipt's currency, with a
  dot for decimals (a receipt printing 12,50 means 12.5).
- Copy only what you can actually read. If the total is blurry, cut off or unreadable, "total" is null: never guess
  it from the items or anything else. A blank or unreadable tip line is null too.
- merchant: just the business name, no address.
- what_it_shows: a few words on what the photo shows (for a receipt that can't be read: "an unreadable receipt")."""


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


def _number(x) -> float | None:
    """217.81, "217.81", "$217.81" or "217,81" -> 217.81."""
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return x
    if isinstance(x, str):
        t = re.sub(r"[^\d.,-]", "", x)
        if re.fullmatch(r"-?\d+,\d{2}", t):
            t = t.replace(",", ".")
        try:
            return float(t.replace(",", ""))
        except ValueError:
            return None
    return None


def _money(x, currency: str) -> str | None:
    x = _number(x)
    if x is None:
        return None
    return f"${x:,.2f}" if currency == "USD" else f"{currency} {x:,.2f}"


def _item(i) -> tuple | None:
    """(name, qty, amount) from [name, qty, amount] or {"name", "qty", "amount"}."""
    if isinstance(i, dict):
        i = [i.get("name"), i.get("qty"), i.get("amount")]
    if not isinstance(i, (list, tuple)) or not i or not isinstance(i[0], str) or not i[0].strip():
        return None
    qty = _number(i[1]) if len(i) > 1 else None
    amount = _number(i[2]) if len(i) > 2 else None
    return i[0].strip(), (int(qty) if isinstance(qty, float) and qty.is_integer() else qty), amount


def describe(data: dict) -> str:
    """The `photo:` line the agent reads."""
    if not data.get("is_receipt"):
        shows = data.get("what_it_shows") or "a photo"
        if "receipt" in shows.lower():  # "an unreadable receipt": still a receipt, the amount is what's missing
            return "a receipt, but the total couldn't be read: ask for the amount"
        return f"not a receipt ({shows})"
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
    items = [_item(i) for i in data.get("items") or []]
    items = [i for i in items if i]
    if items:
        line += "; items: " + "; ".join(
            f"{qty or 1}× {name} {_money(amount, cur) or ''}".rstrip() for name, qty, amount in items[:20])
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
        line = describe(json.loads(match.group(0) if match else text))
        if "couldn't be read" in line:
            log.warning("Photo %s: no total in the reader's answer: %s", url[:80], text[:500])
        return line
    except Exception:
        log.exception("Couldn't read photo %s", url)
        return "a photo that couldn't be read: ask what it was for"
