"""
Random variable generators using the inverse-transform and Box-Muller methods.
All distributions are built on top of Python's random.random() (Mersenne Twister).
"""
import math
import random


def uniform(a: float, b: float) -> float:
    """Uniform distribution on [a, b]."""
    return a + (b - a) * random.random()


def exponential(mean: float) -> float:
    """Exponential distribution with given mean (= 1/rate)."""
    u = random.random()
    while u == 0.0:
        u = random.random()
    return -mean * math.log(u)


def normal(mu: float, sigma2: float) -> float:
    """Normal distribution N(mu, sigma²) via Box-Muller transform."""
    u1 = random.random()
    while u1 == 0.0:
        u1 = random.random()
    u2 = random.random()
    sigma = math.sqrt(sigma2)
    z = math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)
    return mu + sigma * z


def poisson(lam: float) -> int:
    """Poisson distribution with rate lam, via Knuth's algorithm."""
    L = math.exp(-lam)
    k, p = 0, 1.0
    while p > L:
        k += 1
        p *= random.random()
    return k - 1


def discrete_choice(values: list, probs: list):
    """Choose from values according to cumulative probabilities."""
    u = random.random()
    cumulative = 0.0
    for v, p in zip(values, probs):
        cumulative += p
        if u < cumulative:
            return v
    return values[-1]
