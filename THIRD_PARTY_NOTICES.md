# Third-party notices

This project implements the documented HTTP interface of **EdgeBridge** by
Todd Austin and was validated against upstream commit
`dc46d197ffdfa590d7691420a6b67e9cd4a4a6ae`.

- Upstream project: https://github.com/toddaustin07/edgebridge
- Upstream embedded version: `1.2318101200`
- Copyright: 2021–2023 Todd Austin
- License: Apache License 2.0

The Synology implementation is a clean, standard-library implementation with
changes for bounded concurrency, atomic persistence, LAN access controls,
forward-target validation, secret-safe logging, and a read-only dashboard. It
does not bundle the upstream Python source, executable files, or `requests`
dependency.

The manual-address LG ThinQ AEB compatibility surface was validated against
the public protocol descriptions and observed-call implementations below. No
source code or binary from either project is bundled in this package.

- LG ThinQ AEB Relay: https://github.com/efirlus/lgthinq-aeb-relay
  - Reference commit: `2276e6f2ee437a81d0d09243fbfdc2b0ae0ed0fb`
  - License: MIT
- edgebridge-aeb Docker: https://github.com/WooBooung/edgebridge
  - Reference commit: `e43e7c0bf2d6e572f4008bfc1de59d1cfb004ddd`
  - License: Apache License 2.0
