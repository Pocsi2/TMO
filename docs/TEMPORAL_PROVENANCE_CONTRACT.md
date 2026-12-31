# Temporal provenance contract

T is the requested target. K is the knowledge cutoff. An observed version is eligible when its observation and recording times do not follow K, its observation does not follow T, and T belongs to its half-open validity interval. An open end permits declared preservation.

PixelRegionVersion binds the region, content hashes, coordinates, validity and recording time to a content identity. The resolver records candidate decisions and rejects ambiguous versions. A projection manifest binds selected versions, model operations, source and output hashes. Replay verifies the stored inputs and reconstructs the output. Hashes establish integrity against recorded values and do not authenticate the author of a rule.

New requests derive regions from their current source. Cross-request scene identity and automatic discovery remain outside the implemented scope.
