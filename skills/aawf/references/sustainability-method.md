# AAWF Sustainability Reporting

AAWF's mission is to reduce unnecessary AI compute, electricity, and water while keeping answers useful. The gateway currently records provider activity and may calculate provider cost; it does not measure electricity (kWh) or water. Show those fields as **not measured** unless the complete AAWF workload was measured independently. Token reduction inside a call cannot be converted directly into electricity or water saved.

## Published research anchors

These are examples of provider- and infrastructure-specific studies, not AAWF values, universal conversion factors, or per-prompt estimates to apply to AAWF:

- **Median text-call anchor:** Google measured a median Gemini Apps text prompt at about `0.26 mL` of water in its production stack. This is provider- and workload-specific.
- **Efficient-model anchor:** a 2025 infrastructure-aware study estimated several efficient models at under `2 mL` per query across tested input lengths.
- **Long/reasoning upper anchor:** the same study estimated some compute-intensive models above `150 mL` per query. Treat `150 mL` as an observed high anchor, not a maximum.

Sources:

- Elsworth et al., *Measuring the environmental impact of delivering AI at Google Scale* (2025): https://arxiv.org/abs/2508.15734
- Jegham et al., *How Hungry is AI? Benchmarking Energy, Water, and Carbon Footprint of LLM Inference* (2025): https://arxiv.org/abs/2505.09598
- Li et al., *Making AI Less “Thirsty”* (2023), showing that water efficiency varies by location and time: https://arxiv.org/abs/2304.03271

## Reporting rules

1. Report `Electricity (kWh): not measured` and `Water: not measured` when those metrics are unavailable. Do not infer a water value from a research anchor.
2. If provider telemetry supplies electricity or water for the relevant complete workload, report the field and identify it as provider telemetry, with provider, model, site, and date.
3. If an owner asks for an illustrative scenario, label it **illustrative scenario—not measured** in the headline, chart/table, and caption. State the user/workload mix, model/hardware/site assumptions, baseline intensity, cache-hit rate, optimizer and rework overhead, and uncertainty. Subtract extra optimizer and rework consumption from gross avoided use.
4. Show provider calls, reported tokens, and calculated cost separately from electricity and water. Include failures, accepted-answer regressions, and higher-cost cases beside favorable results.
5. Never call a forecast an achieved saving. Do not present a cross-provider water range as an AAWF estimate.

Do not convert water to bottles, cups, or household equivalents unless the user asks. If measurements or all scenario assumptions are missing, leave water **not measured** rather than providing a numeric estimate.
