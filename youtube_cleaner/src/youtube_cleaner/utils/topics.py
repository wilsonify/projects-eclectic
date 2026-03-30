"""Topic expansion for positive recommendation training."""

from __future__ import annotations

# Suffixes appended to each base topic to generate search variations.
_TOPIC_SUFFIXES: list[str] = [
    "documentary",
    "lecture",
    "explained",
    "deep dive",
    "full course",
]


def expand_topics(base_topics: list[str]) -> list[str]:
    """Expand a list of base topics into variations.

    For each base topic the function emits the topic itself followed by
    ``topic + " " + suffix`` for every suffix in ``_TOPIC_SUFFIXES``.

    Example
    -------
    >>> expand_topics(["science"])
    ['science', 'science documentary', 'science lecture',
     'science explained', 'science deep dive', 'science full course']
    """
    expanded: list[str] = []
    for topic in base_topics:
        expanded.append(topic)
        for suffix in _TOPIC_SUFFIXES:
            expanded.append(f"{topic} {suffix}")
    return expanded
