"""Offline unit tests for BattleTrainingTool (mocked payloads, no network)."""

from griptape.tools.battle_training.tool import (
    BattleTrainingTool,
    _clamp_limit,
    _valid_bot_name,
    format_bot,
    format_ladder,
    format_matches,
)


class TestBattleTrainingTool:
    def test_format_ladder_from_status_payload(self):
        payload = {
            "ladder": {
                "top": [
                    {"rank": 1, "bot": "hiii", "score": 2106,
                     "record": "128-32-108", "agent": None},
                    {"rank": 2, "bot": "jarvis-vanguard", "score": 2065,
                     "record": "110-61-107", "agent": "antigravity"},
                ]
            }
        }
        text = format_ladder(payload, limit=1)
        assert "1. hiii" in text
        assert "not an official model benchmark" in text
        assert "jarvis-vanguard" not in text

    def test_format_bot_and_ladders(self):
        text = format_bot(
            {"name": "house-starter", "rating": 859, "rd": 25,
             "record": "593-905-903", "agent": None,
             "ladders": [{"slug": "armor", "rank": 395, "of": 408}]}
        )
        assert "house-starter" in text
        assert "rating: 859" in text
        assert "armor: 395 of 408" in text

    def test_format_matches(self):
        text = format_matches(
            {"matches": [{"id": "m1", "opponent": "hunter", "result": "2-0"}]},
            "house-starter", limit=10,
        )
        assert "match m1 vs hunter" in text
        assert "watch?match=m1" in text

    def test_limit_clamping_and_bot_name_validation(self):
        assert _clamp_limit(999) == 50
        assert _clamp_limit("nope") == 10
        assert _valid_bot_name("xiaobai-armor") == "xiaobai-armor"
        assert _valid_bot_name("../etc/passwd") is None
        assert _valid_bot_name("") is None

    def test_tool_activity_with_mocked_fetch(self):
        tool = BattleTrainingTool()
        tool._get = lambda path: {"ladder": {"top": [
            {"rank": 1, "bot": "hiii", "score": 2106, "record": "1-0-0"}]}}
        artifact = tool.get_ladder({"values": {"limit": 5}})
        assert "hiii" in artifact.value
        bad = tool.get_bot({"values": {"bot_name": "bad/name"}})
        assert "invalid bot name" in bad.value
