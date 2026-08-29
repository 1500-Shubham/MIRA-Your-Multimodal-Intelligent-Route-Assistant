---
name: mira-doc-sync
description: Update docs/PROJECT.md, MIRA's living project document. Use after finishing any piece of work that changed architecture, state, tools, providers or phase status, and whenever asked what MIRA's current state is.
---

# Keeping docs/PROJECT.md current

`docs/PROJECT.md` is MIRA's single source of truth. It is not a changelog and not a diary - it describes the system as it is right now. Anyone reading only this file should be able to work on MIRA.

## What triggers an update

| Change | Sections to touch |
| --- | --- |
| Node, edge or interrupt added or removed | 4 Architecture |
| TripState key added, removed or repurposed | 5 TripState |
| Scoring, weights or constraints changed | 6 Optimisation |
| Validation rule or repair behaviour changed | 7 Validation |
| Provider added, swapped or found unusable | 9 Data sources |
| Phase started or completed | 3 Status |
| Any architectural choice with a tradeoff | 13 Decision Log |
| Question answered or newly raised | 14 Open questions |

## How to write in it

Describe the current state, not the history of getting there. Replace outdated text rather than appending "update:" notes below it.

Keep the tone factual. Where something does not work or is not achievable - a gated API, a coverage gap, an accuracy limit - say so plainly. The value of this document is that it does not oversell.

Decision Log rows are dated, one line of decision and one line of why. The why is the part that matters later.

Move the `Last updated` line to today's date.

## Status vocabulary

Use exactly: `Not started`, `In progress`, `Done`, `Blocked`. If `Blocked`, name what unblocks it in the same row or in Open questions.

## Do not

- Do not restate what the code already says - no function lists, no signatures.
- Do not let it become a task list; work items belong in the conversation, not here.
- Do not leave a stale Status table. It is the first thing anyone reads.
