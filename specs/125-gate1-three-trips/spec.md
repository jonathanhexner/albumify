# spec-125 — Gate 1 on three trips: yardstick, labels and the owner's verdict

**Status:** In Progress 2027-01-01 (owner approved building it: ROADMAP decisions 31-33; W1-W3 built, W4 partly, W5-W6 wait for the Germany and Budapest runs and labels) · **Created:** 2027-01-01 · **Roadmap:** Stage A, Gate 1 (before launch, decision 32) · **Carries:** spec-118 R8, R11

<p class="legend">Colour = type of change: <span class="tag new">NEW</span> <span class="tag chg">CHANGED</span> <span class="tag del">REMOVED</span>. Progress = ● done · ◐ partly done · ○ planned. In the class diagram: ✚ new member · ✎ changed · ✖ removed · unmarked = unchanged.</p>

## 1. Objective

Judge Gate 1 (Best 30 ≥ 90% kept, Best 10 all kept) on Slovakia, Germany and Budapest before launch, with a script
that scores any run against the owner's labels, a page that collects those labels for any run, and agent flags
shown next to the owner's verdicts, so every later quality fix is measured without another manual pass.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● | `scripts/score_review.py` (`ReviewScorer.calc`) scores a run against a `picks_review.json`, matched by file name: kept at Best 10 / Best 30 / all picks, photos the owner wanted that the run misses, picks nobody judged (was spec-118 R8) | `tests/scripts/test_score_review.py::test_reproduces_slovakia`; real: DB run `52776cc5` gives 10/10, 28/30, 219/299 |
| R2 | ● | Best N is cut the way the app cuts it (`AlbumTiers`, at most 2 per scene); a plain score ranking is kept as an option | `test_score_review.py::test_tiers_ranking_caps_a_scene`, `::test_reproduces_slovakia` (both rankings) |
| R3 | ● | The script states the Gate 1 verdict per run: pass, fail, or incomplete (a Best 10 / Best 30 photo has no owner label) | `test_score_review.py::test_gate_verdicts` |
| R4 | ● | A run loads from the local DB (`~/.sim_bench/sim_bench.db` or `--db`, e.g. a recorded copy) or from a review folder's `items.json`; an unknown run or a malformed label file stops with a message naming it | `tests/scripts/test_run_source.py`; `test_score_review.py::test_bad_label_file_is_named` |
| R5 | ● | `scripts/build_picks_review.py` (`PicksReviewBuilder.calc`) writes a labelling folder for any run: `reports/<date>_<trip>_picks_review/` with `items.json`, `items.js`, `review.html`, `img/`, `crops/`; the Slovakia `build_review.py` becomes a thin call into it | `tests/scripts/test_build_picks_review.py`; real: rebuilding Slovakia gives the committed `items.json` |
| R6 | ● | Photos and crops in a labelling folder stay on disk, never in git | `test_build_picks_review.py::test_images_are_git_ignored`; `scripts/check_no_photos.py` in the pre-commit hook |
| R7 | ● | **Agent pre-review:** one `agent_flags.json` per run (agent name, verdict + reasons per photo, same reason list as the owner's page); the page shows each flag on its card, the owner still decides | `test_build_picks_review.py::test_agent_flags_reach_the_page`; `tests/scripts/test_labels.py` |
| R8 | ● | The score report has an agent-vs-owner table: agreement count, agent drops the owner confirmed, owner drops the agent caught, and one row per disagreement | `test_score_review.py::test_agent_disagreements`; real: Slovakia Best 30 agent review in the baseline report |
| R9 | ◐ | Baseline report for Slovakia in `reports/2027-01-01_gate1_baseline/` (report.html, summary.md, EXPERIMENTS.md entry) | real: the report folder |
| R10 | ○ | Labelling pages for Germany (`D:\Google_Germany`) and Budapest (`D:\Budapest2025_Google`) from their recorded runs | real: two review folders open in the browser |
| R11 | ○ | The owner has labels for three trips (Slovakia done) | real: three `picks_review.json` files |
| R12 | ○ | **Gate 1:** the owner judges Best 30 of the three trips; passes at Best 30 ≥ 90% kept and Best 10 all kept on all three; launch waits for it (decision 32) (was spec-118 R11) | real: owner verdict + `score_review.py` numbers in updates.md |

**Definition of done:** R1-R12 ●, the verdict recorded, `/code-review` REVIEW.md with no High finding.

## 3. Plan

```mermaid
flowchart TD
  W1["<b>● W1 Yardstick</b><br/>load a run, load labels, score Best 10 / 30 / all, gate verdict<br/><i>scripts/picks_review/run_source.py (new), labels.py (new),<br/>scripts/score_review.py (new)</i>"]
  C1{{"● checked R1 R2 R3 R4<br/>22 tests · real: DB run 52776cc5 = 10/10, 28/30, 219/299"}}
  W2["<b>● W2 Labelling page for any run</b><br/>generalise the Slovakia builder; page template shared<br/><i>scripts/build_picks_review.py (new), picks_review/review.html (new),<br/>slovakia build_review.py</i>"]
  C2{{"● checked R5 R6<br/>rebuilt Slovakia items.json identical"}}
  W3["<b>● W3 Agent pre-review</b><br/>agent_flags.json, flag on each card, disagreement table<br/><i>labels.py, review.html, score_report.py (new)</i>"]
  C3{{"● checked R7 R8<br/>blind agent review of Slovakia Best 30: 27/30 agree"}}
  W4["<b>◐ W4 Slovakia baseline</b><br/><i>reports/2027-01-01_gate1_baseline/</i>"]
  C4{{"check R9"}}
  W5["<b>○ W5 Germany + Budapest pages; owner labels</b><br/><i>recorded runs (D:\albumify-recorded)</i>"]
  C5{{"check R10 R11"}}
  W6["<b>○ W6 Score three trips; owner verdict</b>"]
  C6{{"check R12"}}
  W1 --> C1 --> W2 --> C2 --> W3 --> C3 --> W4 --> C4 --> W5 --> C5 --> W6 --> C6
  classDef done fill:#FFFFFF,stroke:#1B1714,stroke-width:3px,color:#1B1714
  classDef todo fill:#FFFFFF,stroke:#A89F92,stroke-width:1px,stroke-dasharray:5 4,color:#4A4239
  classDef check fill:#F7F4EE,stroke:#A89F92,color:#1B1714
  class W1,W2,W3 done
  class W4,W5,W6 todo
  class C1,C2,C3,C4,C5,C6 check
```

## 3a. Architecture

```mermaid
flowchart LR
  DB[("sim_bench.db<br/>(local or recorded copy)")] --> RS["RunSource"]
  IT[("items.json")] --> RS
  RS --> B["PicksReviewBuilder"] --> PAGE["review folder:<br/>review.html, items.js, img/ (untracked)"]
  PAGE -- "owner exports" --> LAB[("picks_review.json")]
  AG["agent reviews img/"] --> FL[("agent_flags.json")]
  FL --> B
  RS --> S["ReviewScorer"]
  LAB --> S
  FL --> S
  S --> REP["score.json + score.md<br/>(gate verdict, disagreements)"]
```

## 4. Class diagram

```mermaid
classDiagram
  direction TB
  class RunSource {
    ✚ db_path: Path
    ✚ load(run_prefix) RunRecord
    ✚ from_items(path) RunRecord
  }
  class RunRecord {
    ✚ run_id: str
    ✚ album: str
    ✚ photos: List~RunPhoto~
    ✚ fc_export_dir: str
    ✚ picks() List~RunPhoto~
  }
  class RunPhoto {
    ✚ key: str
    ✚ path: str
    ✚ pick: bool
    ✚ scene: int
    ✚ score: float
  }
  class PicksReview {
    ✚ run_id: str
    ✚ labels: Dict~str, Label~
    ✚ load(path) PicksReview
    ✚ wanted() set
  }
  class AgentFlags {
    ✚ agent: str
    ✚ labels: Dict~str, Label~
    ✚ load(path) AgentFlags
  }
  class ReviewScorer {
    ✚ calc(inputs) ReviewScore
    ✚ rank(run, ranking) List~RunPhoto~
    ✚ score_cut(name, cut, review) TierScore
    ✚ compare_agent(review, agent, run) AgentAgreement
  }
  class ReviewScore {
    ✚ tiers: List~TierScore~
    ✚ missed: List~str~
    ✚ unjudged_picks: List~str~
    ✚ gate: str
    ✚ agent: AgentAgreement
  }
  class PicksReviewBuilder {
    ✚ calc(inputs) BuildResult
    ✚ groups(run, img_dir, sources, agent) list
    ✚ people(fc_dir, crop_dir) list
  }
  class AlbumTiers {
    +calc(inputs) TierResult
  }
  RunSource --> RunRecord
  RunRecord --> RunPhoto
  ReviewScorer --> RunRecord
  ReviewScorer --> PicksReview
  ReviewScorer --> AgentFlags
  ReviewScorer --> AlbumTiers
  ReviewScorer --> ReviewScore
  PicksReviewBuilder --> RunRecord
  PicksReviewBuilder --> AgentFlags
  style RunSource fill:#E3F3E5,stroke:#3E8A4B
  style RunRecord fill:#E3F3E5,stroke:#3E8A4B
  style RunPhoto fill:#E3F3E5,stroke:#3E8A4B
  style PicksReview fill:#E3F3E5,stroke:#3E8A4B
  style AgentFlags fill:#E3F3E5,stroke:#3E8A4B
  style ReviewScorer fill:#E3F3E5,stroke:#3E8A4B
  style ReviewScore fill:#E3F3E5,stroke:#3E8A4B
  style PicksReviewBuilder fill:#E3F3E5,stroke:#3E8A4B
  style AlbumTiers fill:#EEEEEE,stroke:#888888
```

## 5. New files

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| `scripts/picks_review/run_source.py` | `RunSource`, `RunRecord`, `RunPhoto` | one run's photos, picks, scenes, scores from the DB or `items.json` | `load`, `from_items`, `picks` | `db_path` | ● |
| `scripts/picks_review/labels.py` | `PicksReview`, `AgentFlags`, `Label` | read and check owner labels and agent flags | `load`, `wanted` | `labels`, `agent` | ● |
| `scripts/score_review.py` | `ReviewScorer`, `ScoreInputs`, `ReviewScore`, `TierScore`, `AgentAgreement` | score a run against the labels; gate verdict; CLI | `calc`, `rank`, `score_cut`, `compare_agent` | `tiers`, `gate_rate` | ● |
| `scripts/picks_review/score_report.py` | – | `ReviewScore` as markdown (tiers, gate, missed, disagreements) | `render_markdown` | – | ● |
| `scripts/build_picks_review.py` | `PicksReviewBuilder`, `BuildInputs`, `BuildResult` | write a labelling folder for any run; CLI | `calc`, `groups`, `people` | `photo_edge`, `page_size` | ● |
| `scripts/picks_review/review.html` | – | the labelling page template (from the Slovakia page, trip-neutral, shows agent flags) | – | – | ● |
| `scripts/picks_review/agent_review.md` | – | what an agent reviewer checks and the `agent_flags.json` format | – | – | ● |

## 6. Modified files

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `reports/2026-11-13_slovakia26_picks_review/build_review.py` | `build` | the whole builder, Slovakia paths hard-wired | calls `PicksReviewBuilder` with this folder | R5 | ● |

## Decisions, risks, non-goals
- Decided 2027-01-01 (owner, ROADMAP 31-33): the algorithm lane starts now; launch waits for Gate 1 on all three trips;
  the owner labels Germany + Budapest; agents pre-flag obvious failures (blurry, near-duplicate, eyes closed, stranger,
  dull); the owner's labels are the yardstick and disagreements are shown.
- Gate 1 is judged on the app's Best 30 (`AlbumTiers`), not the plain score order; both give 10/10 and 28/30 on Slovakia.
- Photos are matched by file name. Two photos with one name in a run: the first is kept and a warning is logged.
- Risk: agent flags on the cards can anchor the owner. Flags never pre-fill a verdict; the owner still clicks.
- Non-goal: the quality backlog itself (dull photos, bad faces, sharpness filter): each fix gets its own spec, scored with R1.
