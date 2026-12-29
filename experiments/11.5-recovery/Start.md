# Pilot criteria for 11.5

These are proposed pilot criteria for this new experiment. They do not replace the larger test in Entry 11. Freeze them before collecting data.

| Question | Proposed requirement to advance to a larger fresh test |
|---|---|
| Can I trust the comparison? | Dry checks pass, zero replay discrepancies and all ten scored attempts paired |
| Did it stop a real error? | Zero C false or early closes and at least two confirmed angle-related preventions among T1–T4 |
| Can I still pinch? | C completes 2/2 P, 2/2 Q and 2/2 R cycles with no B-only clean success lost |
| Did I actually test recovery? | At least one Q and one R with a measured block during TIP and no invalid interruption between the block and the intended pinch |
| What did it cost? | Report the paired delay and lost cycles, with a proposed median ≤80 ms over at least four jointly clean cycles |

If C prevents errors but misses immediate pinches, describe the trade-off. If T trials never reproduce B's error, label the benefit unproven. If the angle never crosses 30°, C cannot use that trigger. If missing data dominates, improve observability before adjusting thresholds. Leave the combined controller disabled. A promising pilot supports another simulation experiment only.

Fill in Journal-11.5.md. Record actual time including documentation and explain any departures from the plan. At 4 h 20 min of active work, stop collecting new evidence and reserve the remaining 40 minutes for writing. If time is short, finish block 1 only and label it a five-trial pilot. Historical replay alone is an offline study. Do not claim new live results without new captures.
