# spec-125 — Gate 1 on three trips: yardstick, labels and the owner's verdict

**Status:** Draft · **Created:** 2027-01-01 · **Roadmap:** Stage A, Gate 1 (after launch) · **Carries:** spec-118 R8, R11

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span> <span class="tag del">REMOVED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · ✖ removed · unmarked = unchanged.</p>

## 1. Objective

Judge Gate 1 (Best 30 ≥ 90% kept, Best 10 all kept; decided 2026-11-13) on three real trips, with a script that scores
any run against the owner's own labels so every later quality fix is measured without another manual pass.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ○ | `scripts/score_review.py` scores a run against a `picks_review.json`: kept rate at Best 10 / 30 / all and photos the owner wanted that it missed (was spec-118 R8) | `tests/scripts/test_score_review.py::test_reproduces_slovakia` (10/10 and 28/30) |
| R2 | ○ | The owner has labels for three trips (Slovakia done; Germany and Budapest on the same review page) | real: three `picks_review.json` files |
| R3 | ○ | **Gate 1:** the owner judges Best 30 of the three trips in the app; passes at Best 30 ≥ 90% kept and Best 10 all kept (was spec-118 R11) | real: owner verdict in updates.md |

**Definition of done:** R1-R3 ●, the verdict recorded, `/code-review` REVIEW.md with no High finding.

[NEEDS CLARIFICATION] Does launch wait for Gate 1 on all three trips? (asked on the 2027-01-01 road-ahead page, question 3)

## 3. Plan

```mermaid
flowchart TB
  A["scripts/score_review.py: ReviewScorer"] --> B{{"R1"}}
  C["owner labels Germany and Budapest"] --> D{{"R2"}}
  B --> E["score three trips, baseline report"]
  D --> E --> F["owner judges Best 30 in the app"] --> G{{"R3"}}
```

## 3a. Architecture

```mermaid
flowchart LR
  RUN[("run results (DB)")] -- "files / SQL" --> S["score_review.py"]
  LAB[("picks_review.json")] -- "files" --> S
  S -- "files" --> REP["report.html per trip"]
```

## 4. Class diagram

```mermaid
classDiagram
  direction TB
  class ReviewScorer {
    ✚ calc(run, review) ReviewScore
  }
  class ReviewScore {
    ✚ kept_at_10: float
    ✚ kept_at_30: float
    ✚ kept_all: float
    ✚ missed: list
  }
  ReviewScorer --> ReviewScore
  style ReviewScorer fill:#E3F3E5,stroke:#3E8A4B
  style ReviewScore fill:#E3F3E5,stroke:#3E8A4B
```

## 4a. Code sketches

```python
# sketch, not final
class ReviewScorer:
    def calc(self, run: RunPicks, review: PicksReview) -> ReviewScore: ...
```

## 5. New files

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `scripts/score_review.py` | `ReviewScorer`, `ReviewScore` | score a run against the owner's labels | `calc` | – | ○ |
| `tests/scripts/test_score_review.py` | – | R1 | 1+ tests | – | ○ |

## 6. Modified files

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| – | – | – | – | – | – |

## Non-goals
- The quality backlog itself (dull photos, bad faces, sharpness filter): each fix gets its own spec, scored with R1.
