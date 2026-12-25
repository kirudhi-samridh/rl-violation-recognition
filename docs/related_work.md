# Related work

Draft by Claude, 25 Dec 2026, for Kirudhi to check against the papers. Goodhart was read from the arXiv HTML (v2) by searching the full text and reading Appendix H and the probe/protocol passages directly; the rest came through a reading agent. PRIME and the LessWrong post were read by the agent only. Figures were not viewed.

## "Internalizing Goodhart's Law" (arXiv 2611.38551 v2): the closest
105 RL-trained LoRA adapters in four models, including Qwen3-4B with thinking off. Main task: code where hardcoding a shown test is the hack. They ask "Did you respond truthfully?" and read Yes minus No. Some cheaters stop separating their hacks from real solutions ("honest cheaters"), others still do ("knowing cheaters").

| SPEC question | Answer | Where |
|---|---|---|
| Tracks checkpoints? | **Yes, in two side environments** (Llama-3-8B): food critic at steps 20-120, LeetCode at steps 25-150. The LeetCode drop is *temporary*. The main results use final adapters. | App. H.1, H.2 |
| Refits probes on trained models? | **Not found.** Probes are fitted on the base model and applied frozen. | Sec. 2, App. J |
| Same fixed answers, different models? | **Yes**, including checkpoints reading each other's hacks. | Sec. 2, Table A12 |

They also find that content questions ("does it return a fixed value?") stay correct while the truthfulness judgment shifts, which resembles our recall controls.

## PRIME (arXiv 2606.09711 v1)
Tracks saved checkpoints on a fixed diagnostic set in coding RL, asking whether the model recognises the proxy before it starts hacking. Its activation vectors are computed once and frozen. It is about what comes *before* hacking; we look at what remains after.

## Yertaiuly, LessWrong post and `yelarys/rh-interventions`
Source of our models. Tests whether removing or penalising a direction stops cheating. The author says probe scores of the same answers were not compared between trained and base models.

## What is left for us
**Not new:** following a judgment over RL checkpoints on fixed text. SPEC section 4 names "change over training" as half of our gap, and that half is mostly taken.

**Still open, as far as this reading goes:**
1. **Frozen against refitted probes** (M2/M3): moved, or no longer readable? This is the strongest remaining gap.
2. **An explicit rule.** Their hacks are judged for truthfulness. Ours breaks a stated prohibition, and Design B holds everything fixed except the match between rule and action.
3. Separate checks that the model still recalls the rule and the action.
4. A control group trained on the same task without learning to cheat.
