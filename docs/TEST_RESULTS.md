# Verification report — IT 04

Executed on macOS arm64 on 28 December 2026 with Go 1.27.5, .NET SDK 11.0.101, Node 24.24.0, Angular 22.3.4 and Chrome.

| Check | Result |
| --- | --- |
| Go build | PASS |
| C# build | PASS, zero warnings and errors |
| Angular production build | PASS |
| Angular unit tests | PASS 4/4 |
| Go HTTP and SQLite contract | PASS 26/26 |
| C# HTTP and SQLite contract | PASS 26/26 |
| Angular with real Go API, Chrome | PASS |
| Angular with real C# API, Chrome | PASS |
| Shared SQLite, six successful writes with distinct IDs | PASS |
| Go/C# one-command launchers | PASS |
| Submission filename/content restriction scan | PASS |

Browser checks covered all required-field messages, invalid email/phone/date, occupation loading, native date selection with DD/MM/YYYY API payload and date reset, real image upload, successful insert with database-generated ID, automatic reset, manual Clear, and mobile viewport width without horizontal overflow. The API checks included required fields, invalid dates including leap years, invalid occupation/sex, malformed or oversized Base64, database row verification and parameterized text inserts. The shared database contained only generated test records and was temporary.

Not tested: Safari, Firefox, physical mobile devices, production deployment or full image decoding. This is a local prototype.

Screenshot: [successful registration](profile-success.png) (synthetic test data only).
