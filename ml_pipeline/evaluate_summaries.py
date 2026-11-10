"""Evaluation script to benchmark summarization quality using ROUGE metrics.

Computes:
- ROUGE-1 (Unigram overlap - vocabulary recall)
- ROUGE-2 (Bigram overlap - phrasing & technical syntax)
- ROUGE-L (Longest Common Subsequence - structural coherence)
"""

import re
from typing import Dict, List, Set, Tuple


def _tokenize(text: str) -> List[str]:
    """Basic word tokenizer with lowercasing and punctuation stripping."""
    return re.findall(r"\b\w+\b", text.lower())


def _get_ngrams(tokens: List[str], n: int) -> List[Tuple[str, ...]]:
    """Generate n-grams from token list."""
    return [tuple(tokens[i : i + n]) for i in range(len(tokens) - n + 1)]


def compute_rouge_n(hypothesis: str, reference: str, n: int = 1) -> Dict[str, float]:
    """Compute ROUGE-N precision, recall, and F1 score."""
    hyp_tokens = _tokenize(hypothesis)
    ref_tokens = _tokenize(reference)

    if not hyp_tokens or not ref_tokens:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}

    hyp_ngrams = _get_ngrams(hyp_tokens, n)
    ref_ngrams = _get_ngrams(ref_tokens, n)

    if not hyp_ngrams or not ref_ngrams:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}

    ref_counts: Dict[Tuple[str, ...], int] = {}
    for ng in ref_ngrams:
        ref_counts[ng] = ref_counts.get(ng, 0) + 1

    overlap = 0
    hyp_counts: Dict[Tuple[str, ...], int] = {}
    for ng in hyp_ngrams:
        hyp_counts[ng] = hyp_counts.get(ng, 0) + 1

    for ng, count in hyp_counts.items():
        if ng in ref_counts:
            overlap += min(count, ref_counts[ng])

    precision = overlap / len(hyp_ngrams) if hyp_ngrams else 0.0
    recall = overlap / len(ref_ngrams) if ref_ngrams else 0.0
    f1 = (
        (2 * precision * recall) / (precision + recall)
        if (precision + recall) > 0
        else 0.0
    )

    return {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4)}


def _lcs(x: List[str], y: List[str]) -> int:
    """Compute length of Longest Common Subsequence between two token sequences."""
    m, n = len(x), len(y)
    # Using 2 rows for memory efficiency
    prev = [0] * (n + 1)
    curr = [0] * (n + 1)

    for i in range(1, m + 1):
        for j in range(1, n + 1):
            if x[i - 1] == y[j - 1]:
                curr[j] = prev[j - 1] + 1
            else:
                curr[j] = max(prev[j], curr[j - 1])
        prev = list(curr)

    return curr[n]


def compute_rouge_l(hypothesis: str, reference: str) -> Dict[str, float]:
    """Compute ROUGE-L (Longest Common Subsequence) precision, recall, and F1."""
    hyp_tokens = _tokenize(hypothesis)
    ref_tokens = _tokenize(reference)

    if not hyp_tokens or not ref_tokens:
        return {"precision": 0.0, "recall": 0.0, "f1": 0.0}

    lcs_len = _lcs(hyp_tokens, ref_tokens)
    precision = lcs_len / len(hyp_tokens) if hyp_tokens else 0.0
    recall = lcs_len / len(ref_tokens) if ref_tokens else 0.0
    f1 = (
        (2 * precision * recall) / (precision + recall)
        if (precision + recall) > 0
        else 0.0
    )

    return {"precision": round(precision, 4), "recall": round(recall, 4), "f1": round(f1, 4)}


def evaluate_summary(hypothesis: str, reference: str) -> Dict[str, Dict[str, float]]:
    """Compute comprehensive evaluation metrics for a generated summary against ground truth."""
    return {
        "rouge-1": compute_rouge_n(hypothesis, reference, n=1),
        "rouge-2": compute_rouge_n(hypothesis, reference, n=2),
        "rouge-l": compute_rouge_l(hypothesis, reference),
    }


if __name__ == "__main__":
    # Test example
    ground_truth = (
        "Topic: Reinforcement Learning\n"
        "What Was Taught: MDP formulation, policy optimization, and reward shaping for autonomous flight.\n"
        "Terms: MDP, Policy, Reward Function.\n"
        "Key Takeaway: Precise reward design enables stable helicopter control."
    )
    predicted = (
        "Topic: Autonomous Flight and Reinforcement Learning\n"
        "What Was Taught: Markov Decision Process (MDP), policy optimization, helicopter flight maneuvers.\n"
        "Terms to Know: MDP, Policy, Reward.\n"
        "The One Thing to Remember: Good reward design is essential for control."
    )

    scores = evaluate_summary(predicted, ground_truth)
    print("=" * 50)
    print("Academic Benchmark Evaluation Scores:")
    print("=" * 50)
    for metric, vals in scores.items():
        print(f"[{metric.upper()}]: Recall={vals['recall']:.2%}, Precision={vals['precision']:.2%}, F1={vals['f1']:.4f}")
