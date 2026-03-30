"""Tests for topic expansion."""

from __future__ import annotations

from youtube_cleaner.utils.topics import expand_topics


def test_expand_single_topic() -> None:
    """A single topic should produce base + 5 variations."""
    result = expand_topics(["science"])
    assert result[0] == "science"
    assert "science documentary" in result
    assert "science lecture" in result
    assert "science explained" in result
    assert "science deep dive" in result
    assert "science full course" in result
    assert len(result) == 6


def test_expand_multiple_topics() -> None:
    """Multiple topics should each produce base + 5 variations."""
    result = expand_topics(["science", "history"])
    assert len(result) == 12
    assert result[0] == "science"
    assert result[6] == "history"


def test_expand_empty() -> None:
    """Empty input returns empty output."""
    assert expand_topics([]) == []


def test_expand_preserves_order() -> None:
    """Base topic always appears before its variations."""
    result = expand_topics(["math"])
    assert result[0] == "math"
    for item in result[1:]:
        assert item.startswith("math ")
