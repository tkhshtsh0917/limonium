"""The names an episode writes under: the reasons of the rejections it decides, and two keys of its own."""

from __future__ import annotations

# Reason codes of the rejections that the episode decides. A reference that is not known is also a
# reason to turn down a stop, and is named with those.
AFTER_ANSWER = "after_answer"
NO_SUCH_TOOL = "no_such_tool"
SOURCE_NOT_FOUND = "source_not_found"

# The key under which the limits of the harness are put on record in the settings of the task.
HARNESS = "harness"

# The kind of a rejected proposal that is a stretch of output, not an element.
OUTPUT = "output"
