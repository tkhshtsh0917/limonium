"""The guide: what a model is told about writing output that the parser `tags@2` can read."""

from __future__ import annotations

from ..contract import QuoteLimits

_GUIDE = """\
You are researching a question. Work in steps. In each step, think in plain text, then act with the
elements below. Text outside the elements is ignored.

<search>query</search>
  Runs a search. Add question="q2" to say which question it is for.
<open>URL</open>
  Fetches a document.
<note>claim <support>quote</support></note>
  Records a claim. A quote must be copied exactly from a document you were shown and be
  {min_characters} to {max_characters} characters long. Use <refute>quote</refute> for a passage that speaks
  against the claim. Add question="q2" to say which question the claim answers, and as="n1" to name
  the claim for the rest of this output. To add quotes to a claim you already noted, write
  <note claim="c3"><support>quote</support></note>.
<question>text</question>
  Opens a question of its own. Add parent="q1" for a part of another question.
<close question="q2" claims="c3 c5"/>
  Closes a question as answered by those claims. Without claims, the question is given up.
<retract claim="c3">reason</retract>
  Withdraws a claim.
<hypothesis>text</hypothesis>
  Records something you believe but have no source for. It cannot be cited.
<dead_end question="q2">reason</dead_end>
  Records that a question leads nowhere.
<answer cites="c3 n1">answer</answer>
  Ends the task. Cite the claims the answer rests on. A claim can be cited once a quote supports it.
"""


def guide(limits: QuoteLimits) -> str:
    """Return the guide for a task whose quotes must respect ``limits``."""
    return _GUIDE.format(min_characters=limits.min_characters, max_characters=limits.max_characters)
