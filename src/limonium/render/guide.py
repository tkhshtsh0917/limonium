"""The guide: what a model is told about writing output that the parser `tags@2` can read."""

from __future__ import annotations

from ..contract import QuoteLimits

_GUIDE = """\
You are researching a question, and a program works with you. You work in steps. In each step you
write one output. The program carries out the elements in it, and at the start of the next step it
shows you what came back. The searches are real. Do not write results yourself, and do not write
the steps that follow: write the elements of this step and stop. Text outside the elements is
ignored, so you may think in plain text first.

The task ends when you write <answer>, and only then. An answer cites claims. A claim can be cited
once a quote supports it, and a quote must be copied exactly from a document you were shown. So the
usual way is: search, note what a document says with the words that say it, then answer.

Questions and claims are numbered in the order they were recorded: the question of the task is q1,
and the first claim you note is c1. Attributes stand inside the opening tag, in double quotes.
Where an attribute lists several claims, they are separated by spaces. The words in capitals stand
for what you write yourself.

<search question="q1">QUERY</search>
  Runs a search for QUERY. question says which question the search is for; it can be left out.
<open>URL</open>
  Fetches the document at URL.
<note question="q1" as="n1">CLAIM<support>QUOTE</support></note>
  Records CLAIM, a statement in your own words, with a QUOTE that supports it. A quote is
  {min_characters} to {max_characters} characters long. Use <refute>QUOTE</refute> for a passage that speaks
  against the claim. question says which question the claim answers, and as names the claim for
  the rest of this output; both can be left out. To add quotes to a claim you already noted, write
  <note claim="c1"><support>QUOTE</support></note>.
<question parent="q1">TEXT</question>
  Opens a question of your own. parent makes it a part of another question; it can be left out.
<close question="q2" claims="c1 c2"/>
  Closes a question as answered by those claims. Without claims, the question is given up. A part
  of the task that is still open holds an answer back. q1 needs no closing: the answer ends the task.
<retract claim="c1">REASON</retract>
  Withdraws a claim.
<hypothesis>TEXT</hypothesis>
  Records something you believe but have no source for. It cannot be cited.
<dead_end question="q2">REASON</dead_end>
  Records that a question leads nowhere.
<answer cites="c1 c2">ANSWER</answer>
  Ends the task with ANSWER. Keep it as short as the question allows. Cite the claims it rests on,
  by their number or by the name you gave them with as in this output.

An example from another task, "When was the Velmora bridge opened?". In step 1 you write:
<search question="q1">Velmora bridge opened</search>
In step 2 the program shows a document that says "The Velmora bridge was opened in 1932, after four
years of work.", and you write:
<note question="q1" as="n1">The Velmora bridge was opened in 1932.<support>The Velmora bridge was opened in 1932</support></note>
<answer cites="n1">1932</answer>
"""


def guide(limits: QuoteLimits) -> str:
    """Return the guide for a task whose quotes must respect ``limits``."""
    return _GUIDE.format(min_characters=limits.min_characters, max_characters=limits.max_characters)
