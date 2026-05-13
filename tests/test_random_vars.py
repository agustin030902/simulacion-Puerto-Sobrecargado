"""
Statistical validation of random variable generators.
Each test generates a large sample and checks mean/variance against theoretical values.
"""
import math
import random
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.random_vars import uniform, exponential, normal, poisson, discrete_choice

SAMPLES = 100_000
TOLERANCE = 0.03   # 3% relative tolerance on mean/variance


def relative_error(observed, expected):
    if expected == 0:
        return abs(observed)
    return abs(observed - expected) / abs(expected)


def test_uniform():
    random.seed(0)
    a, b = 2.0, 7.0
    samples = [uniform(a, b) for _ in range(SAMPLES)]
    mean = sum(samples) / SAMPLES
    var = sum((x - mean) ** 2 for x in samples) / (SAMPLES - 1)
    expected_mean = (a + b) / 2
    expected_var = (b - a) ** 2 / 12

    assert all(a <= x <= b for x in samples), "Value outside [a,b]"
    assert relative_error(mean, expected_mean) < TOLERANCE, \
        f"Uniform mean off: {mean:.4f} vs {expected_mean:.4f}"
    assert relative_error(var, expected_var) < TOLERANCE, \
        f"Uniform var off: {var:.4f} vs {expected_var:.4f}"
    print(f"[PASS] uniform({a},{b})  mean={mean:.4f} (exp {expected_mean:.4f})  "
          f"var={var:.4f} (exp {expected_var:.4f})")


def test_exponential():
    random.seed(1)
    mean_param = 8.0
    samples = [exponential(mean_param) for _ in range(SAMPLES)]
    mean = sum(samples) / SAMPLES
    var = sum((x - mean) ** 2 for x in samples) / (SAMPLES - 1)
    expected_var = mean_param ** 2

    assert all(x >= 0 for x in samples), "Negative exponential sample"
    assert relative_error(mean, mean_param) < TOLERANCE, \
        f"Exp mean off: {mean:.4f} vs {mean_param:.4f}"
    assert relative_error(var, expected_var) < TOLERANCE * 2, \
        f"Exp var off: {var:.4f} vs {expected_var:.4f}"
    print(f"[PASS] exponential({mean_param})  mean={mean:.4f} (exp {mean_param:.4f})  "
          f"var={var:.4f} (exp {expected_var:.4f})")


def test_normal():
    random.seed(2)
    mu, sigma2 = 12.0, 4.0
    samples = [normal(mu, sigma2) for _ in range(SAMPLES)]
    mean = sum(samples) / SAMPLES
    var = sum((x - mean) ** 2 for x in samples) / (SAMPLES - 1)

    assert relative_error(mean, mu) < TOLERANCE, \
        f"Normal mean off: {mean:.4f} vs {mu:.4f}"
    assert relative_error(var, sigma2) < TOLERANCE, \
        f"Normal var off: {var:.4f} vs {sigma2:.4f}"
    print(f"[PASS] normal({mu},{sigma2})  mean={mean:.4f} (exp {mu:.4f})  "
          f"var={var:.4f} (exp {sigma2:.4f})")


def test_poisson():
    random.seed(3)
    lam = 5.0
    samples = [poisson(lam) for _ in range(SAMPLES)]
    mean = sum(samples) / SAMPLES
    var = sum((x - mean) ** 2 for x in samples) / (SAMPLES - 1)

    assert all(x >= 0 for x in samples), "Negative Poisson sample"
    assert relative_error(mean, lam) < TOLERANCE, \
        f"Poisson mean off: {mean:.4f} vs {lam:.4f}"
    assert relative_error(var, lam) < TOLERANCE, \
        f"Poisson var off: {var:.4f} vs {lam:.4f}"
    print(f"[PASS] poisson({lam})  mean={mean:.4f} (exp {lam:.4f})  "
          f"var={var:.4f} (exp {lam:.4f})")


def test_discrete_choice():
    random.seed(4)
    values = ['small', 'medium', 'large']
    probs = [0.25, 0.25, 0.50]
    samples = [discrete_choice(values, probs) for _ in range(SAMPLES)]
    counts = {v: samples.count(v) for v in values}
    for v, p in zip(values, probs):
        obs = counts[v] / SAMPLES
        assert relative_error(obs, p) < TOLERANCE, \
            f"discrete_choice '{v}' freq off: {obs:.4f} vs {p:.4f}"
    print(f"[PASS] discrete_choice  "
          + "  ".join(f"{v}={counts[v]/SAMPLES:.4f}(exp {p})"
                      for v, p in zip(values, probs)))


if __name__ == '__main__':
    print(f"Running distribution tests with {SAMPLES:,} samples each...\n")
    test_uniform()
    test_exponential()
    test_normal()
    test_poisson()
    test_discrete_choice()
    print("\nAll tests passed.")
