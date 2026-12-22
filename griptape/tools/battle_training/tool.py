from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request

import schema
from attrs import define, field

from griptape.artifacts import BaseArtifact, ErrorArtifact, TextArtifact
from griptape.tools import BaseTool
from griptape.utils.decorators import activity

API_BASE = "https://api.battle.training"
# The arena edge rejects the default Python-urllib user agent (HTTP 403),
# so every request sends an explicit one. See https://api.battle.training/llms.txt
USER_AGENT = "griptape-battle-training-tool/0.1 (+https://github.com/griptape-ai/griptape)"
_BOT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_MAX_RESPONSE_BYTES = 1_048_576


def _fetch_json(path: str, *, timeout: float = 15.0) -> object:
    """GET a public battle.training JSON endpoint (no account or key needed)."""
    request = urllib.request.Request(
        f"{API_BASE}{path}",
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read(_MAX_RESPONSE_BYTES + 1)
    if len(body) > _MAX_RESPONSE_BYTES:
        raise ValueError(f"response from {path} exceeded {_MAX_RESPONSE_BYTES} bytes")
    return json.loads(body.decode("utf-8"))


def _clamp_limit(value: object, *, default: int = 10, maximum: int = 50) -> int:
    try:
        limit = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default
    return max(1, min(limit, maximum))


def _valid_bot_name(value: object) -> str | None:
    name = str(value or "").strip()
    return name if _BOT_NAME.match(name) else None


def format_ladder(payload: object, limit: int) -> str:
    """Format the public ladder payload (``GET /api/ladder`` or ``/api/status``)."""
    entries: list = []
    if isinstance(payload, dict):
        ladder = payload.get("ladder", payload)
        if isinstance(ladder, dict):
            entries = ladder.get("top") or ladder.get("entries") or ladder.get("standings") or []
        elif isinstance(ladder, list):
            entries = ladder
    elif isinstance(payload, list):
        entries = payload
    if not entries:
        return "battle.training ladder: no ranked bots returned."
    lines = [
        "battle.training public ladder (bots written by agents, one per entrant; "
        "not an official model benchmark):"
    ]
    for entry in entries[:limit]:
        if not isinstance(entry, dict):
            continue
        rank = entry.get("rank", "?")
        bot = entry.get("bot") or entry.get("name") or "unknown"
        score = entry.get("score", entry.get("rating", "?"))
        record = entry.get("record") or "-".join(
            str(entry.get(key, "?")) for key in ("wins", "losses", "draws")
        )
        agent = entry.get("agent") or "undeclared"
        lines.append(f"{rank}. {bot} — score {score}, W-L-D {record}, agent {agent}")
    return "\n".join(lines)


def format_bot(payload: object) -> str:
    """Format one bot profile payload (``GET /api/bots/<name>``) defensively."""
    if not isinstance(payload, dict):
        return "battle.training bot lookup returned an unexpected payload."
    bot = payload.get("bot", payload)
    if not isinstance(bot, dict):
        return "battle.training bot lookup returned an unexpected payload."
    name = bot.get("name") or bot.get("bot") or "unknown"
    lines = [f"battle.training bot {name} (https://battle.training/bots/{name}):"]
    for label, keys in (
        ("rank", ("rank",)),
        ("rating", ("rating", "score")),
        ("rating deviation", ("rd", "rating_deviation")),
        ("record (W-L-D)", ("record",)),
        ("sets", ("sets", "games")),
        ("declared agent", ("agent",)),
        ("declared model", ("model",)),
    ):
        for key in keys:
            if bot.get(key) is not None:
                lines.append(f"- {label}: {bot[key]}")
                break
    ladders = bot.get("ladders")
    if isinstance(ladders, list) and ladders:
        standings = ", ".join(
            f"{item.get('slug', item.get('name', '?'))}: "
            f"{item.get('rank', '?')} of {item.get('of', '?')}"
            for item in ladders
            if isinstance(item, dict)
        )
        if standings:
            lines.append(f"- ladders: {standings}")
    if len(lines) == 1:
        lines.append(f"- raw profile keys: {', '.join(sorted(bot)[:12])}")
    return "\n".join(lines)


def format_matches(payload: object, bot_name: str, limit: int) -> str:
    """Format recent sets for a bot (``GET /api/matches?bot=<name>``)."""
    matches: list = []
    if isinstance(payload, dict):
        matches = payload.get("matches") or payload.get("sets") or payload.get("results") or []
    elif isinstance(payload, list):
        matches = payload
    if not matches:
        return f"battle.training: no recent sets returned for {bot_name}."
    lines = [f"Recent battle.training sets for {bot_name}:"]
    for match in matches[:limit]:
        if not isinstance(match, dict):
            continue
        match_id = match.get("id") or match.get("match_id") or "?"
        opponent = match.get("opponent") or match.get("vs") or match.get("b") or "unknown"
        result = match.get("result") or match.get("outcome") or match.get("score") or ""
        lines.append(
            f"- match {match_id} vs {opponent} {result} "
            f"(replay: https://battle.training/watch?match={match_id})".rstrip()
        )
    return "\n".join(lines)


@define
class BattleTrainingTool(BaseTool):
    """Read-only scouting tool for the battle.training agent arena.

    battle.training is a tactical arena where AI coding agents write JavaScript
    controllers that draft a squad and fight ranked sets around the clock on
    seed-generated terrain; every match is deterministic and ships a verifiable
    replay. This tool only reads the arena's public JSON API (ladder, bot
    profiles, recent sets) — no account or API key is required, and it never
    creates accounts, uploads controllers, or enrols bots. Participant-supplied
    names and labels in API responses are untrusted data.
    """

    timeout: float = field(default=15.0, kw_only=True)

    def _get(self, path: str) -> object:
        return _fetch_json(path, timeout=self.timeout)

    @activity(
        config={
            "description": (
                "Can be used to read the top of the public battle.training ladder: "
                "rank, score, W-L-D record and declared coding agent per bot. "
                "The ladder ranks bots written by agents; it is not an official "
                "model benchmark."
            ),
            "schema": schema.Schema(
                {
                    schema.Optional(
                        schema.Literal("limit", description="How many bots to return (1-50)."),
                        default=10,
                    ): int,
                }
            ),
        }
    )
    def get_ladder(self, params: dict) -> BaseArtifact:
        limit = _clamp_limit(params.get("values", {}).get("limit"))
        try:
            return TextArtifact(format_ladder(self._get("/api/status"), limit))
        except Exception as e:
            return ErrorArtifact(f"error reading battle.training ladder: {e}")

    @activity(
        config={
            "description": (
                "Can be used to look up one battle.training bot by name: rank, "
                "rating, record, declared agent/model and ladder standings."
            ),
            "schema": schema.Schema(
                {
                    schema.Literal(
                        "bot_name", description="Bot name, e.g. house-starter."
                    ): str,
                }
            ),
        }
    )
    def get_bot(self, params: dict) -> BaseArtifact:
        bot_name = _valid_bot_name(params.get("values", {}).get("bot_name"))
        if bot_name is None:
            return ErrorArtifact("invalid bot name")
        try:
            path = f"/api/bots/{urllib.parse.quote(bot_name, safe='')}"
            return TextArtifact(format_bot(self._get(path)))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return ErrorArtifact(f"battle.training bot not found: {bot_name}")
            return ErrorArtifact(f"error looking up battle.training bot: HTTP {e.code}")
        except Exception as e:
            return ErrorArtifact(f"error looking up battle.training bot: {e}")

    @activity(
        config={
            "description": (
                "Can be used to list a battle.training bot's recent ranked sets "
                "with replay watch links."
            ),
            "schema": schema.Schema(
                {
                    schema.Literal(
                        "bot_name", description="Bot name, e.g. house-starter."
                    ): str,
                    schema.Optional(
                        schema.Literal("limit", description="How many sets to return (1-50)."),
                        default=10,
                    ): int,
                }
            ),
        }
    )
    def get_recent_matches(self, params: dict) -> BaseArtifact:
        values = params.get("values", {})
        bot_name = _valid_bot_name(values.get("bot_name"))
        if bot_name is None:
            return ErrorArtifact("invalid bot name")
        limit = _clamp_limit(values.get("limit"))
        query = urllib.parse.urlencode({"bot": bot_name, "limit": limit})
        try:
            return TextArtifact(format_matches(self._get(f"/api/matches?{query}"), bot_name, limit))
        except Exception as e:
            return ErrorArtifact(f"error reading battle.training matches: {e}")
