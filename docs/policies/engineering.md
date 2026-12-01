# Research and engineering policy

Future research must focus on interoperability and comply with applicable law. Use devices and systems you are authorized to test. Do not access third-party systems without authorization, redistribute confidential or proprietary material, use leaked source code, or handle proprietary signing material. Record public sources, provenance, exact upstream revisions, applicable licenses, and the origin of test fixtures. Follow [third-party notice requirements](../../THIRD_PARTY_NOTICES.md).

Continuum aims for local-first operation. Gather the minimum diagnostic information needed, obtain consent for collection, and prefer redacted summaries and synthetic data over raw captures. Define retention and access before collecting diagnostic data. Keep Secure Boot and Windows security features enabled in production. Production use must not require a jailbreak.

Use native macOS behavior as the functional benchmark. Before claiming compatibility, document reproducible tests on representative hardware with device models, firmware, OS builds, adapters, and scenarios covered. Measure the relevant audio behavior before claiming Apple-equivalent quality, including bidirectional operation where claimed. Document the method, reference baseline, and limitations alongside the results.

Use the [ADR process](../adr/README.md) to evaluate significant choices when evidence is available.
