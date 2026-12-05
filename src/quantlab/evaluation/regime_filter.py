"""Evaluation-only exact forward oracle, never exported as research features."""

import numpy as np
from scipy.special import logsumexp
from scipy.stats import multivariate_normal

from quantlab.observations import Observations


def forward_probabilities(
    data: Observations, transition, initial, means, covariances, coefficients, signal_decay=1
):
    if type(data) is not Observations:
        raise TypeError("forward oracle requires observable contract")
    if signal_decay != 1:
        raise NotImplementedError("state-age filtering for decay!=1 is unresolved")
    p = np.asarray(transition, dtype=float)
    p = p / p.sum(axis=1, keepdims=True)
    initial = np.asarray(initial, dtype=float)
    initial = initial / initial.sum()
    means = np.asarray(means)
    coefficients = np.asarray(coefficients)
    post = np.empty((len(data.returns), len(p)))
    for t in range(len(data.returns)):
        prior = initial if t == 0 else post[t - 1] @ p
        signal = np.zeros(data.returns.shape[1]) if t == 0 else data.signals[t - 1, :, 0]
        logs = np.array(
            [
                multivariate_normal.logpdf(
                    data.returns[t], mean=means[j] + coefficients[j] * signal, cov=covariances[j]
                )
                for j in range(len(p))
            ]
        )
        with np.errstate(divide="ignore"):
            joint = np.log(prior) + logs
        normalizer = logsumexp(joint)
        if not np.isfinite(normalizer):
            raise FloatingPointError("forward likelihood outside numerical range")
        post[t] = np.exp(joint - normalizer)
    return post


def predictive_mean_variance(data, posterior, transition, means, covariances, coefficients):
    p = np.asarray(transition, dtype=float)
    p = p / p.sum(axis=1, keepdims=True)
    means = np.asarray(means)
    cov = np.asarray(covariances)
    coeff = np.asarray(coefficients)
    q = posterior @ p
    conditional_means = means[None, :, :] + data.signals[:, :, 0][:, None, :] * coeff[None, :, :]
    mean = np.einsum("tk,tkn->tn", q, conditional_means)
    second = np.einsum("tk,kij->tij", q, cov) + np.einsum(
        "tk,tki,tkj->tij", q, conditional_means, conditional_means
    )
    return mean, second - np.einsum("ti,tj->tij", mean, mean)
