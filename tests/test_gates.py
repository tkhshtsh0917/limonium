"""Gates: how far a task has come, when a search has run dry, and what holds an answer back."""

from __future__ import annotations

from limonium import Fetched, Kernel, ManualClock, MemoryBlobStore, MemoryLog, Ports, TaskSpec, TaskView
from limonium.accounting import Prices
from limonium.contract import (
    CanonicalValue,
    Criteria,
    OpType,
    Polarity,
    digest_of,
    query_id,
    question_id,
    text_claim_id,
)
from limonium.gates import (
    CONFLICT_BLOCKING,
    REQUIRED_OPEN,
    NoDetection,
    RateDetection,
    WindowDetection,
    objections,
    progress,
    question_progress,
)

TASK = "task-1"
POLICY = "policy:model@1"
ROOT = "Who founded the company?"
PART = "When was it founded?"
OTHER_PART = "Where is it now?"


class Task:
    """A task driven by hand: each method records what one act of a model would."""

    def __init__(self, *parts: str, min_sources: int = 1) -> None:
        ports = Ports(log=MemoryLog(), blobs=MemoryBlobStore(), clock=ManualClock())
        self.kernel = Kernel.open(TaskSpec(TASK, ROOT, Criteria(0, min_sources)), ports)
        self.blobs = ports.blobs
        self.root = self.question(ROOT)
        self.parts = [self.question(part, parent=self.root) for part in parts]
        self._made = 0

    def question(self, text: str, *, parent: str | None = None) -> str:
        body: dict[str, CanonicalValue] = {"question_id": question_id(TASK, text), "text": text}

        if parent is not None:
            body["parent"] = parent

        self.kernel.record(OpType.QUESTION_OPENED, POLICY, body)

        return question_id(TASK, text)

    def step(self, tokens: int = 10) -> None:
        """Begin a step with a model call that costs ten times ``tokens``: nothing of its context is cached."""
        self.kernel.next_step()
        context = (chr(ord("a") + self.kernel.step % 26) * (4 * tokens)).encode()
        body: dict[str, CanonicalValue] = {
            "role": "policy",
            "model": "model@1",
            "params_hash": digest_of({}),
            "input_blob": self.blobs.put(context),
            "output_blob": self.blobs.put(b""),
            "tokens_in": 0,
            "tokens_cached": 0,
            "tokens_out": 0,
            "wall_ms": 0,
        }

        self.kernel.record(OpType.MODEL_CALLED, "kernel", body)

    def search(self, question: str | None = None, *, new: bool = True, text: str | None = None) -> None:
        """Search for ``question``. The search returns a page new to the task, or nothing."""
        self._made += 1
        text = text or f"query {self._made}"
        query = query_id("corpus@1", text)
        body: dict[str, CanonicalValue] = {"query_id": query, "text": text, "tool": "corpus@1"}
        results: list[CanonicalValue] = []

        if question is not None:
            body["for_question"] = question

        self.kernel.record(OpType.QUERY_ISSUED, POLICY, body)

        if new:
            page = Fetched("corpus@1", f"https://example.org/{self._made}", f"site-{self._made}.example", self._page())
            self.kernel.record_source(page)
            results.append({"url": page.url, "raw_blob": self.blobs.put(page.content)})

        self.kernel.record(OpType.QUERY_RETURNED, "kernel", {"query_id": query, "results": results, "wall_ms": 0})

    def find(self, question: str | None = None, polarity: Polarity = Polarity.SUPPORT) -> str:
        """Note a claim for ``question`` and anchor a quote from a page of its own to it."""
        self._made += 1
        self.kernel.record_source(
            Fetched("corpus@1", f"https://example.org/{self._made}", f"site-{self._made}.example", self._page())
        )
        claim = self.note(f"Fact number {self._made} holds.", question)
        self.kernel.anchor(claim, f"fact number {self._made} holds", polarity)

        return claim

    def note(self, text: str, question: str | None = None) -> str:
        body: dict[str, CanonicalValue] = {"claim_id": text_claim_id(TASK, text), "text": text}

        if question is not None:
            body["for_question"] = question

        self.kernel.record(OpType.CLAIM_NOTED, POLICY, body)

        return text_claim_id(TASK, text)

    def close(self, question: str, *claims: str) -> None:
        body: dict[str, CanonicalValue] = {"question_id": question, "outcome": "answered" if claims else "abandoned"}

        if claims:
            body["by_claims"] = sorted(claims)

        self.kernel.record(OpType.QUESTION_CLOSED, POLICY, body)

    def retract(self, claim: str) -> None:
        self.kernel.record(OpType.CLAIM_RETRACTED, POLICY, {"claim_id": claim, "reason_text": "Withdrawn."})

    def exhausted(self, detector: RateDetection | WindowDetection | NoDetection, *, max_steps: int = 100) -> set[str]:
        """Ask ``detector`` as the next step begins."""
        view = TaskView(self.kernel.state, self.kernel.entries(), self.blobs)

        return set(detector.exhausted(view, self.kernel.step + 1, max_steps))

    def _page(self) -> bytes:
        return f"Page {self._made} says that fact number {self._made} holds.".encode()


def test_a_task_that_has_found_nothing_has_come_nowhere() -> None:
    assert progress(Task().kernel.state) == 0


def test_a_quote_and_the_claim_it_makes_citable_count_as_progress() -> None:
    task = Task()

    task.find()

    assert progress(task.kernel.state) == 1 + 2


def test_a_quote_counts_even_when_its_claim_cannot_be_cited_yet() -> None:
    task = Task(min_sources=2)

    task.find()

    assert progress(task.kernel.state) == 1


def test_a_quote_against_a_claim_counts_as_progress_too() -> None:
    task = Task()

    task.find(polarity=Polarity.REFUTE)

    assert progress(task.kernel.state) == 1


def test_a_quote_that_a_judge_found_to_say_nothing_does_not_count() -> None:
    task = Task()
    claim = task.find()
    verdict: dict[str, CanonicalValue] = {
        "claim_id": claim,
        "span_id": task.kernel.state.claims[claim].links[0].span_id,
        "verdict": "neutral",
        "score": 5_000,
        "tier": 1,
    }

    task.kernel.record(OpType.LINK_JUDGED, "judge:nli@1", verdict)

    assert progress(task.kernel.state) == 0


def test_an_answered_question_counts_as_progress() -> None:
    task = Task(PART)

    task.close(task.parts[0], task.find(task.parts[0]))

    assert progress(task.kernel.state) == 1 + 2 + 4


def test_a_question_given_up_does_not_count_as_progress() -> None:
    task = Task(PART)

    task.close(task.parts[0])

    assert progress(task.kernel.state) == 0


def test_a_withdrawn_claim_takes_its_progress_back() -> None:
    task = Task()

    task.retract(task.find())

    assert progress(task.kernel.state) == 0


def test_a_question_has_come_as_far_as_its_own_claims() -> None:
    task = Task(PART, OTHER_PART)
    part, other = task.parts

    task.find(part)
    task.find(part)
    task.find(other)
    task.find()

    assert (question_progress(task.kernel.state, part), question_progress(task.kernel.state, other)) == (6, 3)
    assert question_progress(task.kernel.state, task.root) == 0


def test_a_question_comes_further_with_each_of_its_parts_that_is_answered() -> None:
    task = Task(PART, OTHER_PART)
    part, other = task.parts

    task.close(part, task.find(part))
    task.close(other)

    assert question_progress(task.kernel.state, task.root) == 4
    assert question_progress(task.kernel.state, part) == 1 + 2


def test_nothing_holds_an_answer_back_in_a_task_without_parts() -> None:
    task = Task()

    assert objections(task.kernel.state, [task.find(task.root)], []) == []


def test_a_part_of_the_task_that_is_open_holds_an_answer_back() -> None:
    task = Task(PART)

    assert objections(task.kernel.state, [], []) == [REQUIRED_OPEN]


def test_a_part_that_is_answered_or_given_up_holds_nothing_back() -> None:
    task = Task(PART, OTHER_PART)
    part, other = task.parts

    task.close(part, task.find(part))
    task.close(other)

    assert objections(task.kernel.state, [], []) == []


def test_a_part_whose_claim_no_longer_holds_holds_an_answer_back_again() -> None:
    task = Task(PART)
    claim = task.find(task.parts[0])

    task.close(task.parts[0], claim)
    task.retract(claim)

    assert objections(task.kernel.state, [], []) == [REQUIRED_OPEN]


def test_a_part_whose_search_has_run_dry_holds_nothing_back() -> None:
    task = Task(PART, OTHER_PART)

    assert objections(task.kernel.state, [], task.parts) == []
    assert objections(task.kernel.state, [], task.parts[:1]) == [REQUIRED_OPEN]


def test_a_question_opened_while_the_task_runs_holds_nothing_back() -> None:
    task = Task()

    task.step()
    task.question(PART, parent=task.root)

    assert objections(task.kernel.state, [], []) == []


def test_a_contested_claim_on_a_question_the_answer_rests_on_holds_it_back() -> None:
    task = Task()
    cited = task.find(task.root)
    disputed = task.find(task.root)

    task.kernel.anchor(disputed, "Page 2 says that fact", Polarity.REFUTE)

    assert objections(task.kernel.state, [cited], []) == [CONFLICT_BLOCKING]


def test_a_contested_claim_elsewhere_holds_nothing_back() -> None:
    task = Task()

    task.step()
    part = task.question(PART, parent=task.root)
    cited = task.find(task.root)
    disputed = task.find(part)
    loose = task.find()

    task.kernel.anchor(disputed, "Page 2 says that fact", Polarity.REFUTE)
    task.kernel.anchor(loose, "Page 3 says that fact", Polarity.REFUTE)

    assert objections(task.kernel.state, [cited, task.find()], []) == []
    assert objections(task.kernel.state, [], []) == []


def test_a_conflict_on_a_question_whose_search_has_run_dry_holds_nothing_back() -> None:
    task = Task()
    cited = task.find(task.root)

    task.kernel.anchor(task.find(task.root), "Page 2 says that fact", Polarity.REFUTE)

    assert objections(task.kernel.state, [cited], [task.root]) == []


def test_everything_that_holds_an_answer_back_is_named() -> None:
    task = Task(PART)
    cited = task.find(task.root)

    task.kernel.anchor(task.find(task.root), "Page 2 says that fact", Polarity.REFUTE)

    assert objections(task.kernel.state, [cited], []) == [REQUIRED_OPEN, CONFLICT_BLOCKING]


def test_no_detection_finds_nothing() -> None:
    task = Task()

    for _ in range(5):
        task.step()
        task.search(task.root, new=False)

    assert task.exhausted(NoDetection()) == set()
    assert NoDetection().name == "none@0"


def test_the_window_finds_a_question_whose_last_three_searches_returned_nothing_new() -> None:
    task = Task()

    for new in (True, False, False):
        task.search(task.root, new=new)

    before = task.exhausted(WindowDetection())
    task.search(task.root, new=False)

    assert before == set()
    assert task.exhausted(WindowDetection()) == {task.root}


def test_the_window_waits_for_three_searches() -> None:
    task = Task()

    task.search(task.root, new=False)
    task.search(task.root, new=False)

    assert task.exhausted(WindowDetection()) == set()
    assert task.exhausted(WindowDetection(window=2)) == {task.root}
    assert (WindowDetection().name, WindowDetection(window=2).name) == ("window@0+w3", "window@0+w2")


def test_the_window_takes_searches_in_the_order_they_were_made() -> None:
    task = Task()

    for text in ("a", "b", "c", "d"):
        task.search(task.root, new=False, text=text)

    task.search(task.root, new=True, text="a")

    assert task.exhausted(WindowDetection()) == set()


def test_the_window_leaves_out_a_search_that_has_not_returned() -> None:
    task = Task()

    for _ in range(3):
        task.search(task.root, new=False)

    waiting: dict[str, CanonicalValue] = {"query_id": query_id("corpus@1", "slow"), "text": "slow", "tool": "corpus@1"}
    task.kernel.record(OpType.QUERY_ISSUED, POLICY, {**waiting, "for_question": task.root})

    assert task.exhausted(WindowDetection()) == {task.root}


def test_the_window_looks_at_each_question_by_its_own_searches() -> None:
    task = Task(PART, OTHER_PART)
    part, other = task.parts

    for _ in range(3):
        task.search(part, new=False)
        task.search(other, new=True)
        task.search(new=False)

    assert task.exhausted(WindowDetection()) == {part}


def test_the_window_finds_only_questions_that_are_pending() -> None:
    task = Task(PART)

    for _ in range(3):
        task.search(task.parts[0], new=False)

    task.close(task.parts[0])

    assert task.exhausted(WindowDetection()) == set()


def test_the_rate_names_what_it_was_set_up_with() -> None:
    assert RateDetection().name == "rate@0+w3+late2+rho10+out40+bytes4@1"
    assert RateDetection(prices=Prices(5, 20), window=4, late_factor=3).name == "rate@0+w4+late3+rho5+out20+bytes4@1"


def test_the_rate_finds_a_question_whose_last_three_searches_brought_nothing() -> None:
    task = Task()

    for _ in range(3):
        task.step()
        task.search(task.root)

    unread = task.exhausted(RateDetection())
    task.step()

    assert unread == set()
    assert task.exhausted(RateDetection()) == {task.root}


def test_the_rate_does_not_find_a_question_that_comes_forward_as_fast_as_the_task() -> None:
    task = steady_task(steps=5)

    assert task.exhausted(RateDetection(), max_steps=100) == set()


def test_the_rate_raises_the_bar_once_half_of_the_steps_are_taken() -> None:
    task = steady_task(steps=5)

    assert task.exhausted(RateDetection(), max_steps=10) == set()
    assert task.exhausted(RateDetection(), max_steps=9) == {task.root}
    assert task.exhausted(RateDetection(late_factor=1), max_steps=9) == set()


def steady_task(steps: int) -> Task:
    """A task in which every search brings one claim with its quote, noted in the step after."""
    task = Task()

    for step in range(steps):
        task.step()

        if step > 0:
            task.find(task.root)

        task.search(task.root)

    return task


def test_the_rate_finds_a_question_whose_searches_bring_less_than_they_did() -> None:
    task = slowing_task()

    # The last three searches that were read brought 3 for 300; all six brought 15 for 600.
    assert task.exhausted(RateDetection()) == {task.root}


def test_the_rate_holds_cheap_searches_to_less() -> None:
    task = slowing_task(early_tokens=20, late_tokens=1)

    # The last three brought 3 for 30; all six brought 15 for 630.
    assert task.exhausted(RateDetection()) == set()


def slowing_task(early_tokens: int = 10, late_tokens: int = 10) -> Task:
    """A task whose first searches bring two claims each, and whose later ones one claim between them."""
    task = Task()

    for finds, tokens in ((0, early_tokens), (2, early_tokens), (2, early_tokens), (0, late_tokens), (0, late_tokens)):
        task.step(tokens)

        for _ in range(finds):
            task.find(task.root)

        task.search(task.root)

    task.step(late_tokens)
    task.find(task.root)
    task.search(task.root)
    task.step()

    return task


def test_the_rate_pays_once_for_a_step_with_two_searches() -> None:
    task = Task()

    task.step()
    task.search(task.root)
    task.step()
    task.find(task.root)
    task.search(task.root)
    task.search(task.root)
    task.step()
    task.find(task.root)
    task.step()

    # Three searches in two steps brought 6 for 200, which is what all searches brought.
    assert task.exhausted(RateDetection()) == set()


def test_the_rate_pays_once_for_a_step_whatever_it_searched_for() -> None:
    task = Task()

    for finds in (0, 2, 1, 1):
        task.step()

        for _ in range(finds):
            task.find(task.root)

        task.search(task.root)
        task.search()

    task.step()
    task.find(task.root)

    # The last three searches for the question brought 9 for 300; the task has 15 for 400.
    assert task.exhausted(RateDetection()) == {task.root}


def test_the_rate_looks_at_each_question_by_its_own_searches() -> None:
    task = Task(PART, OTHER_PART)
    part, other = task.parts

    for step in range(4):
        task.step()

        if step > 0:
            task.find(other)

        task.search(part)
        task.search(other)

    task.step()
    task.find(other)

    assert task.exhausted(RateDetection()) == {part}


def test_the_rate_counts_what_searches_for_no_question_cost_the_task() -> None:
    task = Task()

    for finds in (0, 2, 2, 0, 0):
        task.step()

        for _ in range(finds):
            task.find(task.root)

        task.search(task.root)

    for _ in range(4):
        task.step(tokens=100)
        task.search()

    task.step()
    task.find(task.root)
    task.step()

    # The last three searches for the question brought 3 for 300. The task has 15 for 4,500 by now.
    assert task.exhausted(RateDetection()) == set()


def test_the_rate_finds_a_question_that_lost_what_it_had() -> None:
    task = Task()
    claims = []

    for step in range(4):
        task.step()

        if step > 0:
            claims.append(task.find(task.root))

        task.search(task.root)

    task.step()
    claims.append(task.find(task.root))

    for claim in claims[1:]:
        task.retract(claim)

    assert task.exhausted(RateDetection()) == {task.root}


def test_the_rate_finds_only_questions_that_are_pending() -> None:
    task = Task(PART)

    for _ in range(4):
        task.step()
        task.search(task.parts[0])

    task.close(task.parts[0])

    assert task.exhausted(RateDetection()) == set()


def test_the_rate_finds_only_what_brought_nothing_in_a_log_without_model_calls() -> None:
    task = Task(PART, OTHER_PART)
    part, other = task.parts

    for step in range(5):
        task.kernel.next_step()

        if step > 0:
            task.find(other)

        task.search(part)
        task.search(other)

    assert task.exhausted(RateDetection()) == {part}
