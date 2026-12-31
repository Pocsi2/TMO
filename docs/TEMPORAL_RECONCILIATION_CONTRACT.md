# Temporal reconciliation contract

Projection and factual observation remain separate immutable artifacts. Reconciliation requires verified inputs, checks their identities and hashes, compares pixels and records the comparison separately. Region operations are checked against projected pixels. A dimension mismatch is reported explicitly.

The reconciled image currently uses the factual image verbatim. Difference maps and region evidence describe measured changes. Semantic changes remain unknown. Reopening and export read existing artifacts. Cancellation is an explicit separate command.
