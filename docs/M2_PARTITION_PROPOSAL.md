# Proposed M2 real-data partition boundaries

**Pending human approval.** Choose boundaries by calendar before inspecting return
values. The intervals below refer to UTC label realization timestamps and are
half-open. Reject a sample from a partition if its target interval crosses a
partition boundary. An earlier eligible observation may warm up a causal feature.

| Partition | Interval |
|---|---|
| Discovery | Before 2015-01-01T00:00:00Z |
| Development | From 2015-01-01T00:00:00Z to 2020-01-01T00:00:00Z |
| Sealed final | From 2020-01-01T00:00:00Z onward, within the approved frozen snapshot |

These proposed dates are administrative cutoffs. The approved version must name
the source, the frozen end of the sample and the boundary file commit. The final
rows must be separately provisioned and hashed; discovery receives only its
versioned dataset. No real return data was inspected in proposing these dates.
