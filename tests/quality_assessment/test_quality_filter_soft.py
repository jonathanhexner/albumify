"""spec-127 R6: filter_quality removes only under the floor; the soft band passes and is listed."""
from __future__ import annotations

import yaml

from sim_bench.pipeline.steps.configs.filter_quality import FilterQualityConfig
from sim_bench.quality_assessment.quality_filter import FilterInputs, QualityFilter

PROD = yaml.safe_load(open("configs/pipeline.yaml", encoding="utf-8"))["filter_quality"]


def _filter():
    cfg = FilterQualityConfig(**PROD)
    return QualityFilter(cfg.min_iqa_score, cfg.min_sharpness, cfg.min_sharpness_floor)


class ut_QualityFilterSoft:
    def test_production_config(self):
        cfg = FilterQualityConfig(**PROD)
        assert (cfg.min_sharpness, cfg.min_sharpness_floor, cfg.sharpness_measure) == (0.2, 0.1, "region")
        assert FilterQualityConfig().min_sharpness_floor == 0.1        # code default = production

    def test_floor_soft_band_and_sharp(self):
        res = _filter().calc(FilterInputs(iqa={"low": 0.5, "soft": 0.5, "ok": 0.5, "dull": 0.1},
                                          sharpness={"low": 0.05, "soft": 0.15, "ok": 0.3, "dull": 0.15}))
        assert res.passed == {"soft", "ok"}
        assert res.soft == {"soft": 0.15}
        reasons = {v.path: v.reason for v in res.verdicts}
        assert reasons["soft"].startswith("Soft (sharpness 0.15 < 0.2)")
        assert reasons["low"] == "Sharpness 0.05 < threshold 0.1"
        assert reasons["dull"].startswith("IQA 0.10 < threshold 0.3")   # low IQA still removes a soft photo

    def test_no_floor_is_the_old_hard_cut(self):
        res = QualityFilter(0.3, 0.2).calc(FilterInputs(iqa={"soft": 0.5}, sharpness={"soft": 0.15}))
        assert res.passed == set() and res.soft == {}

    def test_step_uses_region_and_writes_soft(self):
        from sim_bench.pipeline.context import PipelineContext
        from sim_bench.pipeline.steps.filter_quality import FilterQualityStep
        ctx = PipelineContext()
        ctx.iqa_scores = {"a": 0.5, "b": 0.5}
        ctx.sharpness_scores = {"a": 0.05, "b": 0.05}            # whole frame: both would be removed
        ctx.sharpness_region_scores = {"a": 0.5, "b": 0.15}      # sharpest tile: a sharp, b soft
        FilterQualityStep().process(ctx, dict(PROD))
        assert ctx.active_images == {"a", "b"} and ctx.soft_images == {"b": 0.15}
