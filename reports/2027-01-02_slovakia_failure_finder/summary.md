# Slovakia failure finder, spec-125 loop round 1 (2027-01-02)

**Goal:** classify every disagreement between run a212e2bb's picks (sharpness fix) and the owner's November labels; name the code behind the top kinds. Analysis only (Neon read, no code changes, no runs).

**Score:** Best 10 10/10; Best 30 24/26 (92%, 4 unlabelled incl. a building front and a brochure board); all picks 214/288 (74%); wanted 248, missed 34.

| Kind (74 drops + 34 missed) | Count |
|---|---|
| Near-duplicate kept | 40 |
| Dull / low value picked | 15 |
| Face / people | 15 |
| Quality / sharpness filter | 10 |
| Ranking | 7 |
| Near-duplicate dropped (owner wanted both) | 3 |
| Scene cut | 1 |
| Other (12 are label gaps) | 17 |

55 of 74 drops have a same-moment twin among the picks.

1. **Duplicates compared only inside a face sub-group** (`BestPicker._face_groups`, the `cluster_by_identity` key; `pick_unclustered` never compares no-scene photos; `NearDuplicates` only labels). Fix: a removal step over all picks (similarity >= 0.85, <= 10 min). Simulated: Best 30 92 -> 96%, all 74 -> 79%, but Best 10 10 -> 9 (the higher score was the owner's choice in only 25 of 42 split pairs), so it needs a better within-moment chooser.
2. **No interest signal:** 13 of 15 dull picks are no-scene photos kept at score >= 0.4; score bars and tag rules don't separate them. Fix: a keep score learned from the labels, or an AI judge; widen triage_content. No direct Best 30 gain.
3. **Eyes unread on 64% of faces:** 0.5 fallback for faces under 50 px at 768 px; the penalty fires only below 0.5; all 5 "eyes closed" picks score 0.5; smile never above 0.29 when read. Fix: score on larger crops, treat 0.5 as unknown, drop smile until calibrated. Best 30 92 -> 96% (overlaps fix 1).

**Blurry:** the 9 wanted photos still removed are sharp at 100%; whole-frame sharpness on the 768 px copy with a hard 0.2 cut. The sharpest-of-16-tiles measure brings back 7 of 9; fix = region measure + relative cut; missed 34 -> 25-27, no Best 30 gain.

**Best 30 drops:** 193038 duplicates 193032 (similarity 0.835 < 0.85; the owner kept the lower-scored one); 122355 eyes score is the 0.5 fallback, its twin sits in no scene.

Report: `report.html`; data: `failures.json`; samples `img/` (untracked); photos `D:\Slovakia26`.
