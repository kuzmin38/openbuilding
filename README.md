# OpenBuilding

[Русский](README.ru.md) · [Data model and API](docs/API.md)

OpenBuilding is a local-first, open-source maintenance workspace for residential building engineering systems. It is designed around the practical work of building operators and plumbing technicians: documenting systems, tracking incidents, recording riser conditions, and checking units during an inspection.

**Status: 0.1.0, early prototype.** It is a standalone implementation inspired by a real building-maintenance workflow. It contains no customer records, original customer-specific code, chat transcripts, or production integrations. No claims are made about user adoption or production reliability.

## Features

- Building register and editable engineering passports (heating, water supply, drainage, equipment, access, notes).
- Riser register with explicit link to unit numbers and manually recorded open/closed/unknown state.
- Incident tracking from open to in progress to resolved.
- Inspections with checked/no-access/finding outcomes. No-access units remain pending; findings must have a note. Unlisted units cannot be recorded by mistake.
- Dashboard, event journal and JSON export, in Russian and English. All records are stored in SQLite on the operator's machine.

## Quick start

Requires Python 3.9+; no additional runtime dependencies. From the repository directory:

```sh
python3 -m openbuilding --db demo.sqlite3 --demo examples/demo.json
```

Open **http://127.0.0.1:8765**. The example contains two entirely fictional buildings. The import requires an empty database. On later launches, omit `--demo`:

```sh
python3 -m openbuilding --db demo.sqlite3
```

For an empty workspace, use a different file (`--db buildings.sqlite3`). The server binds to loopback only. To change port, use `--port 8766`.

### Try the demo

1. Select Demo Building A. Review its passport and risers.
2. Open Inspections; unit 5 is pending because access was unavailable.
3. Record a checked result for unit 5 and verify that the pending count becomes zero.
4. Open Incidents, resolve the fictional incident, and review the dashboard.
5. Export JSON to obtain a full snapshot of the workspace.

## Tests

```sh
python3 -m unittest discover -s tests -v
```

Automated tests cover data validation, status transitions, inspection rules, demo data, export, and HTTP handler behavior using in-memory streams. The project includes a CI workflow for future GitHub publication.

## Security and scope

This version is a **single-user local prototype**. Do not expose it directly on a network or use it for production records without authentication, access controls, backup and recovery procedures, and a privacy review. Riser status is recorded manually; the application does not operate valves or other equipment. Avoid storing identifying tenant information or access credentials. Local database files are excluded from Git. Do not attach real exports to issues.

Voice recognition, messenger integrations, automatic AI reports, equipment measurements and multi-user permissions are future work. The initial prototype deliberately has no AI API keys or external services. It does not duplicate the original customer installation.

## Contributing

Use fictional examples in issues and tests. Explain the maintenance workflow, expected behavior, and a reproducible case. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT (see [LICENSE](LICENSE)). Applies only to this standalone implementation; no former customer data or proprietary materials are included.
