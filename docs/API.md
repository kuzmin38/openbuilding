# Data model / Модель данных

SQLite: `buildings` → `passport`, `risers`, `incidents`; `risers` → `inspections` → `visits`. `events` records user-entered changes. Riser unit membership is an explicit array of unique positive integers within the building unit count. In v0.1 unit numbering is consecutive 1..N; future versions may support commercial rooms and nonconsecutive identifiers.

`GET /api/state` returns the complete local snapshot; `GET /api/export` returns the same as a downloadable JSON file. The report counts unresolved incidents, closed risers, and unfinished inspection visits; visits without access are unfinished.

Requests use JSON objects. The local POST endpoints accept:

| Endpoint | Required fields |
| --- | --- |
| `/api/building` | `name`, `location`, `floors`, `units` |
| `/api/passport` | `building_id`, `section`, `content` |
| `/api/riser` | `building_id`, `label`, `system`, `units` (array) |
| `/api/riser-state` | `riser_id`, `state` |
| `/api/incident` | `building_id`, `title`, optional `detail` |
| `/api/incident-status` | `incident_id`, `status` |
| `/api/inspection` | `riser_id`, `title` |
| `/api/visit` | `inspection_id`, `unit`, `result`, optional `note` (required for `finding`) |

Allowed states: riser `unknown/open/closed`; incident `open/in_progress/resolved`; visit `checked/no_access/finding`. A visit is the latest recorded result for a unit in a specific inspection. Prior events remain in the journal. This is a lightweight development API, not a public authenticated service.

Русский: связи и ограничения перечислены выше; все записи привязаны к идентификаторам здания, стояка и обхода. У состояния `no_access` сохраняется необходимость повторного посещения. API доступен только на loopback. Никаких команд управления оборудованием не существует. Примечания и данные выгрузок не предназначены для публикации.
