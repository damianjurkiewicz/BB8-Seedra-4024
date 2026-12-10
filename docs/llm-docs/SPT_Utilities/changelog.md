---
title: "Changelog"
category: "SPT_Utilities"
source_html: "SPT_Utilities/changelog.html"
---

# Changelog

## [4.0.2] - 2025-09-24

### Fixed

- FB_Component_JsonFileHandler: changed internal datatype that was creating a warning message when compiling
- FB_TreeIndexBased: muted compiler warnings and added protection against using the 'Nodes' variable without being properly referenced.

## [4.0.1] - 2025-07

### Fixed

- FB_Component_JsonFileHandler: Error detection of 1807 when creating a directory

## [4.0] - 2025-05-20

### Compiled

- Using TwinCAT 3.1.4026

## [3.9] - 2025-04-14

### Finalizing

- Internal updates and cleanup

## [3.3] - 2025-04-11

### Sync

- Implement same version number across all SPT libraries

### Added

- Code formatting and comments

## [3.2.4] - 2025-02-25

### Update

- New calculations for managing rollover in FIFO and Ring buffers
- New error checking for valid references in all buffers

## [3.2.3] - 2024-01-04

### Added

- Features to Json File Handler, create path, create file, resolve to any type.

### Fixed

- Dependency on INC1 in Buffer FBs

## [3.2.2] - 2024-01-04

### Added

- Added FB_Component_JsonFileHandler

## [3.2.1] - 2023-11-13

### Added

- Added FBs for handling arrays of type ANY

## [3.2.0] - 2023-06-02

### Added

- Added license file to project (MIT License)

## [3.0.3] - 2023-05-12

### Changed

- Corrected library references

## [3.0.2] - 2023-04-06

### Added

- Moved Tracing listener interfaces and function blocks from SPT_Tracing library (now deprecated)
- Added FB_SimpleRateLimiter

## [3.0.1] - 2022-10-18

### Added

- Added analog scaling function F_ApplyScaling

## [3.0.0] - 2022-10-05

### Added

- Initial release
