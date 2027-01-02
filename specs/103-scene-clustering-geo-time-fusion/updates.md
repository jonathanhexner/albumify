# spec-103 — Progress & verification updates

**Spec:** [spec.md](spec.html) · [tasks.md](tasks.html) · roadmap stage: **B (optional)** · see [ROADMAP.md](../../ROADMAP.html)

**Status:** Parked 2026-12-28 (was: In Progress) since 2026-07-22 — `build_scene_distance` step wired, gated off by default. Labels (T1) and ARI metric (T4) open.

## 2026-12-28 — Parked (owner decision 28)

Not active; status was 'In Progress'. New status: Parked 2026-12-28. Reason: geo-time scenes; ROADMAP: parked (spec-118 after-launch backlog). List: [stale specs 2026-12-28](../../docs/project/stale_specs_2026-12-28.html).

## 2026-12-04 — Status check against the roadmap (management review)

Roadmap: [ROADMAP](../../ROADMAP.html) · review: [status 2026-12-04](../../docs/project/productization_status_2026-12-04.html) · plan: [productization plan 2026-11-22](../../docs/project/productization_plan_2026-11-22.html).

No work since 2026-07-22; the step stays gated off. Time/geo-aware scenes are listed in spec-118's after-launch
quality backlog. Recommendation to the owner: park until after launch (no decision recorded yet).

## How it was verified
- Three trips eyeballed: the additive time+visual blend over-merged (a 4-minute-apart pair wrongly glued) and a
  hand-rolled single-linkage clusterer chained a 49-photo "scene". Superseded by the one-sided short-range
  boost fed to the existing HDBSCAN. `ut_SceneDistance_never_pushes_apart` guards the shape.
- Report: `reports/2026-07-21_scene_clustering_fusion/`. LEARNINGS 2026-07-22.

## Reports & artifacts
| Artifact | What it shows |
|---|---|
| [Scene clustering fusion report](../../reports/2026-07-21_scene_clustering_fusion/report.html) | Budapest / Austria / Germany: unplaceable-orphan bucket shrank 27→15, 104→69, 191→94 (−34…−51%); time does most of it, GPS refines; Germany (34% GPS) improved most. Correctness vs hand labels still open |
| [REVIEW](REVIEW.html) | code review of the gated-off step |
