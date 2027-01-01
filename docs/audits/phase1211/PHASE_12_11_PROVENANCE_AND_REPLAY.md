# Provenance and replay
A scene revision is the SHA-256 of canonical scene JSON. Rule revision hashes include the declared revision and content. Each selected rule inventory entry records event ID, revision, append sequence, recording time and revision hash. Inline rules use the request event authority. Version selection filters by recorded time <= K and applies rule validity at T using half-open intervals. Source pixels are verified through existing pixel version records.

Replay loads the originally bound rule events and verifies revision, sequence and content before rendering. A later event cannot change an existing replay, including after a wall-clock rollback. A new historical query using only a wall-clock K can still admit a later append if the system clock moves backwards. A persisted cutoff watermark would be required to eliminate this limitation for new queries. Hashes do not authenticate real-world time or source authorship.

The manifest records Qt version, renderer version and PNG encoding. Byte equivalence across arbitrary Qt/encoder versions is not guaranteed. Source, projection, factual image and reconciliation remain separate.
