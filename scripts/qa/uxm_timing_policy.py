"""Owner-approved provisional hosted UI stabilization policy (HF16).

Original predecessor caps and evidence stay immutable. Never discard, retry or
subtract platform delays from a measured sample. A first observed search is
reported separately, not treated as a warm app latency or proof of a cold IME.
"""
from statistics import median

from qualification import require

POLICY = 'hooklab.uxm.timing.stabilization.v3'
TRIALS = 7
SEARCH_TRIALS = TRIALS + 1
COLD_SEARCH_CEILING_NS = 6_000_000_000
QUANTUM = 50_000_000


def validate_samples(samples, count=TRIALS):
    require(type(samples) is list and len(samples) == count and
            all(type(v) is int and 0 < v <= 120_000_000_000 for v in samples),
            'Invalid stabilization timing samples')


def evaluate(samples, cap, *, count=TRIALS, warm_search=False):
    validate_samples(samples, count)
    require(type(cap) is int and 0 < cap <= 120_000_000_000, 'Invalid predecessor timing cap')
    # A modest 20% scheduling margin, rounded upward to 50ms, for full
    # emulator journeys; warm search retains the original 1-second target.
    target = cap if warm_search else ((cap * 6 + 5 * QUANTUM - 1) // (5 * QUANTUM)) * QUANTUM
    ceiling = 2 * cap
    middle = median(samples)
    return {'policy': POLICY, 'samples': samples, 'median_ns': middle,
            'median_target_ns': target, 'max_ns': max(samples), 'cap_ns': cap,
            'absolute_ceiling_ns': ceiling, 'pass': middle <= target and max(samples) <= ceiling}


def search(samples):
    validate_samples(samples, SEARCH_TRIALS)
    result = evaluate(samples[1:], 1_000_000_000, warm_search=True)
    cold = samples[0]
    return {**result, 'first_search_ns': cold, 'first_search_ceiling_ns': COLD_SEARCH_CEILING_NS,
            'first_search_pass': cold <= COLD_SEARCH_CEILING_NS,
            'pass': result['pass'] and cold <= COLD_SEARCH_CEILING_NS}


def hook_detail(samples, cap):
    """Owner-reviewed M02 complete transition; retain the frozen reference cap."""
    require(cap == 650_000_000 and type(cap) is int, 'Hook-detail predecessor cap drift')
    result = evaluate(samples, cap)
    return {**result, 'median_target_ns': 1_000_000_000,
            'absolute_ceiling_ns': 2_000_000_000,
            'pass': result['median_ns'] <= 1_000_000_000 and result['max_ns'] <= 2_000_000_000}


def session_remove(samples, cap):
    """HF21 owner-approved expanded secure-dialog journey, not direct removal."""
    require(type(cap) is int and cap == 450_000_000, 'Session removal predecessor cap drift')
    result = evaluate(samples, cap)
    return {**result, 'policy': 'hooklab.uxm.timing.session-remove.hf21.v1',
            'comparison_kind': 'expanded-journey', 'median_target_ns': 1_200_000_000,
            'absolute_ceiling_ns': 1_800_000_000,
            'pass': result['median_ns'] <= 1_200_000_000 and result['max_ns'] <= 1_800_000_000}
