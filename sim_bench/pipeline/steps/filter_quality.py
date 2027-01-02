"""Filter quality step - filter images by quality thresholds (logic: ``quality_assessment/quality_filter.py``)."""

from sim_bench.pipeline.base import BaseStep, StepMetadata
from sim_bench.pipeline.context import PipelineContext, StepDecision
from sim_bench.pipeline.registry import register_step
from sim_bench.pipeline.steps.configs._validate import validate_step_config
from sim_bench.pipeline.steps.configs.filter_quality import FilterQualityConfig
from sim_bench.quality_assessment.quality_filter import FilterInputs, QualityFilter


@register_step
class FilterQualityStep(BaseStep):
    """Filter images based on quality score thresholds."""

    def __init__(self):
        self._metadata = StepMetadata(
            name="filter_quality",
            display_name="Filter by Quality",
            description="Filter out images that don't meet quality thresholds (IQA, sharpness).",
            category="filtering",
            requires={"iqa_scores"},
            produces={"quality_passed", "active_images"},
            depends_on=["score_iqa"],
            config_schema=FilterQualityConfig.model_json_schema(),
        )

    def process(self, context: PipelineContext, config: dict) -> None:
        # spec-033 P-G: typo'd key raises ValidationError instead of silently defaulting.
        cfg = validate_step_config("filter_quality", config)
        used = {"min_iqa_score": cfg.min_iqa_score, "min_sharpness": cfg.min_sharpness,
                "min_sharpness_floor": cfg.min_sharpness_floor, "sharpness_measure": cfg.sharpness_measure}
        # spec-127: judged on the sharpest region (old cache rows: the whole frame stands in)
        sharpness = {**context.sharpness_scores, **context.sharpness_region_scores}             if cfg.sharpness_measure == "region" else context.sharpness_scores
        result = QualityFilter(cfg.min_iqa_score, cfg.min_sharpness, cfg.min_sharpness_floor).calc(FilterInputs(
            iqa=context.iqa_scores, sharpness=sharpness, unscored=getattr(context, "unscored_images", ())))
        for v in result.verdicts:
            context.step_decisions.append(StepDecision(
                item_id=v.path, item_type="image", step="filter_quality", decision=v.decision, reason=v.reason,
                config_used=used, metrics={"iqa_score": v.metrics.get("iqa"), "sharpness": v.metrics.get("sharpness")}
                if v.metrics else {}))
            # spec-032: the same decision as a typed FilterContext entry (downstream reads ctx.filters.active)
            context.filters.record(v.path, filter_name="image_quality", rejected=not v.passed, reason=v.reason,
                                   measured=dict(v.metrics))
        context.quality_passed = result.passed
        context.soft_images = dict(result.soft)
        context.active_images = result.passed.copy()
        context.report_progress(
            "filter_quality", 1.0,
            f"Passed {len(result.passed)}/{len(result.verdicts)} images "
            f"(IQA>={cfg.min_iqa_score}, sharpness>={cfg.min_sharpness})")
