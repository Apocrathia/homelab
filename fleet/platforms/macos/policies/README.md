# macOS policies: osquery checks for Macs

Thirteen app policies that install or update the Fleet-maintained apps declared
under `software:` in `fleets/home.yml`, plus two CIS assessment suites:
`cis-macos-26-l1.yml` (macOS 26 Tahoe Level 1) and the six
`cis-macos-27-*.yml` files (macOS 27 Golden Gate), each scoped to its macOS
version label declared in `fleet/default.yml`. Home loads this tree through
`paths: ../platforms/**/policies/**/*.yml` in `fleets/home.yml`.

> **Navigation**: [← Back to macOS platform assets](../README.md)
