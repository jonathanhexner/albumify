# spec-127 updates (newest first)

## 2027-01-02 — drafted, offline evidence gathered

Spec and tasks written from the Slovakia failure finder (run a212e2bb). Offline data pulled from Neon (results,
photos, faces, scene embeddings; 36 filtered photos embedded locally with DINOv2). Baseline reproduced:
`-m scripts.score_review --db neon --run a212e2bb` = Best 10 10/10, Best 30 24/26, all 214/288; 42 split pairs,
composite picks the owner's frame in 25.

| Claim | Evidence |
|---|---|
| 768 px face crops misread small faces | 1,194 Slovakia faces, open/closed agreement with the original: under 20 px 65/95 (768) vs 152/177 (1536 detail); 20-30 px 87/128 vs 119/138; 30-40 px 77/102 vs 97/107 |
| Eyes threshold 0.5 is miscalibrated | at 0.5 the 1536 reader flags 81 of 171 owner-kept photos with faces; 0.15 on faces >= 30 px flags 8 kept, 9 dropped, 2 of 5 owner "eyes closed" |
| Whole-frame sharpness is reproduced offline | recomputed on the 768 px copies: max difference 0.000 from the stored values (715 photos) |
