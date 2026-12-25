"""Let the local model turn a sentence into a blueprint request.

The model only chooses the item, the rate and the belt.  The blueprint itself
comes from the generator, so the model cannot invent a layout or a number of
machines.  Talks to the loopback llama.cpp server and nothing else.
"""
from __future__ import annotations

import json
import re
import urllib.request
from typing import Any, Sequence

LOCAL_AI_URL = "http://127.0.0.1:8080/v1/chat/completions"
MAX_CHOICES = 60
MAX_REQUEST = 400


# What players call things; a small model does not know these.
NICKNAMES = {
    "red science": "automation science pack", "green science": "logistic science pack",
    "blue science": "chemical science pack", "black science": "military science pack",
    "purple science": "production science pack", "yellow science": "utility science pack",
    "white science": "space science pack", "green circuit": "electronic circuit",
    "red circuit": "advanced circuit", "blue circuit": "processing unit",
}


def _plain_names(request: str) -> str:
    """Replace nicknames with the game's names."""
    for nickname, name in NICKNAMES.items():
        request = re.sub(rf"\b{nickname}(s?)\b", rf"{name}\1", request, flags=re.IGNORECASE)
    return request


class AssistantError(ValueError):
    """The request could not be turned into a blueprint request."""


def _words(text: str) -> set[str]:
    """Lower-case words with plural endings removed."""
    words = set()
    for word in re.findall(r"[a-z]+|\d+", text.lower()):
        if len(word) > 3 and word.endswith("ies"):
            word = word[:-3] + "y"
        elif len(word) > 3 and word.endswith("s"):
            word = word[:-1]
        words.add(word)
    return words


def shortlist(request: str, items: Sequence[str]) -> list[str]:
    """Return the items whose names share words with the request.

    A small model picks far better from a few names than from hundreds.
    """
    said = _words(request)
    scored = []
    for item in items:
        name = _words(item.replace("-", " "))
        shared = len(name & said)
        if shared:
            scored.append((-shared / len(name), -shared, item))
    return [item for *_, item in sorted(scored)][:MAX_CHOICES] or list(items)


def ask(request: str, items: Sequence[str], belts: Sequence[str] = (),
        url: str = LOCAL_AI_URL, timeout: float = 120) -> dict[str, Any]:
    """Return ``{"item", "per_minute" or None, "belt" or None}`` for a sentence."""
    request = _plain_names(request.strip()[:MAX_REQUEST])
    if not request:
        raise AssistantError("Say what you want to build")
    if not items:
        raise AssistantError("No items are loaded yet")
    choices = shortlist(request, items)
    schema = {"type": "object", "additionalProperties": False,
              "required": ["item", "per_minute", "belt"],
              "properties": {
                  "item": {"type": "string", "enum": choices},
                  "per_minute": {"type": "number"},
                  "belt": {"type": "string", "enum": ["", *belts]}}}
    body = {
        "messages": [
            {"role": "system", "content":
                "You read a Factorio player's request and answer in JSON. item: the thing "
                "to produce. per_minute: the amount per minute they asked for, or 0 if they "
                "gave none (multiply an amount per second by 60). belt: the belt they named, "
                "or an empty string."},
            {"role": "user", "content": request}],
        "temperature": 0,
        "max_tokens": 200,
        "chat_template_kwargs": {"enable_thinking": False},
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "blueprint_request", "schema": schema}},
    }
    try:
        call = urllib.request.Request(url, json.dumps(body).encode(),
                                      {"Content-Type": "application/json"})
        with urllib.request.urlopen(call, timeout=timeout) as reply:
            content = json.load(reply)["choices"][0]["message"]["content"]
        answer = json.loads(content)
        item = answer["item"]
        rate = float(answer.get("per_minute") or 0)
        belt = answer.get("belt") or None
    except OSError as exc:
        raise AssistantError("The local AI is not answering. Start it with Launch game.") from exc
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise AssistantError("The local AI gave an unreadable answer; try rewording") from exc
    if item not in choices:
        raise AssistantError(f"The local AI named an unknown item: {item}")
    # Only keep a number the player actually wrote.
    wanted = 0 < rate <= 100000 and re.search(r"\d", request)
    return {"item": item, "per_minute": rate if wanted else None,
            "belt": belt if belt in belts else None}
