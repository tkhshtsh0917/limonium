# The log and the contract

What a log means does not depend on the language that reads it. The encoding of ops, the identifiers and the rules that derive state form the contract (`limonium.contract`, version 0). Two implementations of the contract must produce the same bytes and the same identifiers for the same input.

## Ops and entries

An op has a type from a fixed vocabulary of 28 (`OpType`), an actor, a step and a body whose fields the vocabulary lists. An entry is an op with its position in the log (`seq`) and its time. Each entry has exactly one byte form: canonical JSON, one line, with object members in a fixed order, no insignificant white space and integers only.

| Ops about | Types |
| --- | --- |
| sources | `SOURCE_FETCHED`, `TEXT_EXTRACTED`, `SOURCE_INVALIDATED` |
| questions and searches | `QUESTION_OPENED`, `QUESTION_CLOSED`, `QUERY_ISSUED`, `QUERY_RETURNED`, `DEAD_END_NOTED` |
| claims and their support | `CLAIM_NOTED`, `LINK_ANCHORED`, `HYPOTHESIS_NOTED`, `CLAIM_RETRACTED`, `LINK_JUDGED`, `CLAIMS_EQUATED`, `CLAIMS_DISTINGUISHED`, `EQUATION_REVOKED`, `CONFLICT_RESOLVED` |
| the run | `TASK_OPENED`, `MODEL_CALLED`, `VIEW_RENDERED`, `PROPOSAL_REJECTED`, `STOP_REQUESTED`, `STOP_VETOED`, `ANSWER_COMMITTED`, `CHECKPOINTED`, `RUN_RESUMED`, `TASK_SEALED`, `LEAD_IMPORTED` |

`TASK_OPENED` records the criteria and the versions that opened the task: the parser, the renderer, the detector of exhausted searches, the contract, the Unicode version and the extractor.

## Folding

`fold` turns a log into the state of its task, checking on the way the invariants every recorded op satisfies. A log that breaks one is rejected with the name of the invariant (`LogInvariantError`). `state_hash` gives one digest for a state, so two readers can compare states without comparing logs.

## The head of a log

The head of a log is one digest for its entries up to a position, in their order. Before the first entry it is the SHA-256 digest of `limonium-log@0` and a line feed; every entry moves it on. A manifest names the head after every segment it lists, so a reader can say which segment does not continue the one before it (`log_head`, `extend_head`).

## Conformance data

The directory [`conformance/v0`](https://github.com/tkhshtsh0917/limonium/tree/main/conformance/v0) pins the contract down for implementations in any language: the vocabulary, valid logs with the head and state hash after every entry and the standing of every claim at the end, logs that must be rejected with the invariant each breaks, and anchoring vectors. The tests compare with it and never write it.

The contract is a draft. Until it is frozen, a change to it changes the contract version, the conformance data and the documentation together.
