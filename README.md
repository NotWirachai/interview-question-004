# Example.com — Profile registration (IT 04)

Technical assessment 04. A responsive Angular registration form with two interchangeable REST API implementations (Go and C# / ASP.NET Core). Both use the same SQLite schema and generate record IDs in the database. The UI uses the same request contract with either backend.

## Prerequisites

- Node.js 24 (tested with 24.24.0), npm 11, Angular 22.3.4 (installed from the lockfile)
- Go 1.27.5 (or Go with automatic toolchain download enabled)
- .NET SDK 11.0.101, Microsoft.Data.Sqlite 11.0.1
- Python 3 and Google Chrome for the integrated test suite

Official SDKs: [Go](https://go.dev/dl/), [.NET](https://dotnet.microsoft.com/download), [Node.js](https://nodejs.org/).
No external database, credentials, or cloud account are needed. Use the stable versions above or compatible patch releases.

## Run locally

For one-command startup (macOS/Linux):
```sh
./run-local.sh go
# Or, with the other backend:
./run-local.sh csharp
```
The launcher detects the project-local SDK if present, checks the ports, and stops both servers on Ctrl+C. Alternatively, open two terminals from the repository root. Use an absolute path for the SQLite database if you want both implementations to share one file.

### Option A: Go backend

Terminal 1:

```sh
cd backend-go
PROFILE_DB="../profiles.db" go run .
```

Terminal 2:

```sh
cd frontend
npm ci
npm start
```

### Option B: C# backend

Terminal 1:

```sh
cd backend-csharp
PROFILE_DB="../profiles.db" dotnet run
```

Terminal 2:

```sh
cd frontend
npm ci
npm run start:csharp
```

Open **http://localhost:4200**. Go listens on 127.0.0.1:8081; C# listens on 127.0.0.1:8082. Angular proxies `/api` to the chosen backend. Stop each terminal with Ctrl+C. The database is created automatically; it persists locally and is excluded from Git.

## Requirements

| Requirement | Implementation |
| --- | --- |
| IT 04-1 | Responsive form with First Name, Last Name, Email, Phone, Profile, Birth Day, Occupation and Sex |
| Mandatory fields | All eight validated on client and server; invalid requests do not insert records |
| Email/phone/date | Email format, optional + followed by 8–15 digits, real calendar date DD/MM/YYYY (Gregorian; no future dates), native calendar picker or typed input |
| Occupation | Mock list from GET /api/occupations |
| Profile | PNG/JPEG/WebP max 2 MiB; file read as Base64, canonical Base64 stored in SQLite, type signature checked server-side |
| IT 04-2 | Successful insert returns HTTP 201 with database-generated ID; displays “save data success” + Record ID and resets all form fields |
| Clear | Clears inputs, radio buttons, select, file and validation/success messages without inserting |

The phone rule permits international digits and preserves domestic leading zeros. The image checks are size, canonical encoding and format signatures, not a full image decoder or malware scan. The application is a local assessment prototype, not a production identity system.

## API

| Method and path | Result |
| --- | --- |
| GET /api/health | 200, backend and health status |
| GET /api/occupations | 200, array of mock occupation strings |
| POST /api/profiles | 201, saved ID + message; 400 for invalid input; 413 for oversized bodies |

Request body:

```json
{
  "firstName": "Example",
  "lastName": "Person",
  "email": "person@example.com",
  "phone": "0812345678",
  "birthDay": "29/02/2000",
  "occupation": "Engineer",
  "sex": "Female",
  "profileBase64": "<Base64 image bytes without data-URL prefix>"
}
```

Success: `{"id":1,"message":"save data success"}`. Validation errors contain a message and field-keyed `errors` object. The frontend retains input if the server rejects the request.

## Database

`profiles`: `id INTEGER PRIMARY KEY AUTOINCREMENT`, required first/last name, email, phone, birth_date (ISO YYYY-MM-DD), occupation, sex, profile_base64, created_at (UTC). SQL parameters are used for inserts. SQLite WAL permits both implementations to use the same local file. Real profile data, build outputs, and dependency folders must not be submitted.

## Test

From repository root, first run `npm ci` in frontend, then:

```sh
python3 tests/run_all.py
```

Requires four unused loopback ports (8081, 8082, 14201, 14202), and installed Chrome. Set TEST_PORTS=18081,18082,14201,14202 to use alternate ports while the local app is running. The script builds both implementations and Angular, runs frontend unit tests, exercises identical API validation/storage checks, and executes the actual browser workflow through each backend. It creates a disposable shared database and terminates only servers it starts.

Individual tests:
- `cd frontend && npm test -- --watch=false`
- `cd frontend && npm run build`
- `cd backend-go && go build ./...`
- `cd backend-csharp && dotnet build`

## Project structure

```text
interview-question-004/
├── backend-go/
│   ├── main.go                   # HTTP routes, validation, SQLite persistence
│   ├── go.mod                    # Go module and dependencies
│   └── go.sum                    # Dependency checksums
├── backend-csharp/
│   ├── Program.cs                # ASP.NET Core API, validation, SQLite
│   ├── Example.ProfileApi.csproj # .NET project and package references
│   └── packages.lock.json        # Locked NuGet dependencies
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── app.ts            # Reactive form and API calls
│   │   │   ├── app.html          # Registration form template
│   │   │   ├── app.css           # Component styles
│   │   │   ├── app.config.ts     # HTTP client configuration
│   │   │   └── app.spec.ts       # Frontend unit tests
│   │   ├── main.ts               # Angular bootstrap
│   │   ├── index.html            # Application HTML shell
│   │   └── styles.css            # Global styles
│   ├── e2e/
│   │   └── profile.spec.ts       # Playwright registration workflow
│   ├── public/                   # Static browser assets
│   ├── angular.json              # Angular build configuration
│   ├── package.json              # Scripts and dependencies
│   ├── package-lock.json         # Locked npm dependencies
│   ├── proxy.conf.json           # Go API proxy
│   └── proxy.csharp.json         # C# API proxy
├── tests/
│   ├── api_contract.py           # Shared HTTP and database assertions
│   ├── run_all.py                # Isolated integration test runner
│   └── run_local.py              # Local process launcher
├── docs/
│   ├── TEST_RESULTS.md           # Verification report
│   └── profile-success.png       # Sample successful submission
├── global.json                   # .NET SDK version
├── run-local.sh                  # One-command startup
├── .gitignore                    # Excludes dependencies and local data
└── README.md                     # Setup, usage, API and architecture
```

### Request flow

```text
            Angular UI (port 4200)
                      │ HTTP /api
             ┌────────┴────────┐
             ▼                 ▼
     Go API (8081)      C# API (8082)
             │                 │
             └────────┬────────┘
                      ▼
              SQLite profiles.db
```

Choose one backend at startup. Both implementations independently validate the same JSON contract and persist records in the same database schema. The database, SDK installation, dependencies and build outputs are generated locally and excluded from Git.

Repository name: `interview-question-004`. The source is ready for a local Git repository; the owner may create and upload their own repository.

See [test results and screenshot](docs/TEST_RESULTS.md).
