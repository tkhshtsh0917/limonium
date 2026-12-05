"""The names an episode writes under: the reasons of the rejections it decides, and keys of its own."""

from __future__ import annotations

# Reason codes of the rejections that the episode decides. A reference that is not known is also a
# reason to turn down a stop, and is named with those.
AFTER_ANSWER = "after_answer"
NO_SUCH_TOOL = "no_such_tool"
SOURCE_NOT_FOUND = "source_not_found"
ALREADY_SEARCHED = "already_searched"

# The key under which the limits of the harness are put on record in the settings of the task.
HARNESS = "harness"
# The key, among those limits, under which the advisers of the harness are named by the kind of advice.
ADVISERS = "advisers"
# The key, among those limits, under which the writer of notes is named.
STATE_WRITER = "state_writer"
# The key, among those limits, that says what becomes of a repeated search, when it is not carried out again.
REPEATS = "repeats"
# The key, among those limits, that says a quote not found again is told so, when it is.
QUOTE_REPEATS = "quote_repeats"

# The kind of a rejected proposal that is a stretch of output, not an element.
OUTPUT = "output"
