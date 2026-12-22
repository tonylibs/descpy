# local-storage Specification

## Purpose

Keeps descpy's data in one file per user, creates and upgrades it without losing data, and reports storage problems without exposing internal details.

## Requirements

### Requirement: Keep app data in one per-user file
The sidecar SHALL keep its data in one SQLite database named `descpy.db`, in the app data folder of the current user. When `DESCPY_DATA_DIR` is set, the sidecar SHALL use that folder instead.

#### Scenario: Default location
- **GIVEN** `DESCPY_DATA_DIR` is not set
- **WHEN** the sidecar uses its storage
- **THEN** the database is in the app data folder that the operating system gives the current user

#### Scenario: Location is overridden
- **GIVEN** `DESCPY_DATA_DIR` names a folder
- **WHEN** the sidecar uses its storage
- **THEN** the database is in that folder, and the default folder is not touched

### Requirement: Create storage on first use
The sidecar SHALL create the folder and the database when it first uses storage and they are missing. A health check counts as use. Importing or starting the sidecar, and opening `/docs`, SHALL NOT create, open or change them.

#### Scenario: First run
- **GIVEN** the data folder does not exist
- **WHEN** the sidecar first uses its storage
- **THEN** the folder and an up-to-date database exist, and the request succeeds

#### Scenario: Only the documentation is opened
- **GIVEN** the data folder does not exist
- **WHEN** the sidecar starts and a client opens `/docs`
- **THEN** the data folder still does not exist

### Requirement: Upgrade the database before using it
Before the first use of storage in each run, the sidecar SHALL apply every migration that the database does not have yet, in order. It SHALL apply no migration twice. The migrations SHALL ship inside the Python package.

#### Scenario: Existing database is up to date
- **GIVEN** a database that an earlier run brought up to date
- **WHEN** the sidecar starts again and uses its storage
- **THEN** no migration runs, and the stored data is unchanged

#### Scenario: Existing database is older
- **GIVEN** a database at an earlier migration with stored data
- **WHEN** the sidecar first uses its storage
- **THEN** only the missing migrations run, and the stored data is kept, including rows that refer to a table that a migration rebuilds

#### Scenario: Sidecar is installed as a package
- **GIVEN** the sidecar was installed from its built wheel, without the source tree
- **WHEN** it first uses its storage
- **THEN** the database is brought up to date

### Requirement: Apply each migration completely or not at all
When a migration fails, the sidecar SHALL leave the database as it was before that migration, keep the migrations before it, and report a storage failure. The next use of storage SHALL try again from the failed migration.

#### Scenario: A migration fails halfway
- **GIVEN** a migration that creates a table and then fails
- **WHEN** the sidecar upgrades the database
- **THEN** that table does not exist, earlier migrations are kept, and the sidecar reports a storage failure

#### Scenario: The cause is fixed
- **GIVEN** an upgrade that stopped at a failed migration
- **WHEN** the cause is gone and storage is used again
- **THEN** the failed migration and the ones after it are applied

#### Scenario: A migration breaks a reference
- **GIVEN** a migration that leaves a row referring to a row that no longer exists
- **WHEN** the sidecar upgrades the database
- **THEN** that migration is undone, and the sidecar reports a storage failure

### Requirement: Refuse a database from a newer descpy
When the database has a migration that this version does not know, the sidecar SHALL report a storage failure and SHALL NOT change the database.

#### Scenario: User goes back to an older version
- **GIVEN** a database that a newer descpy upgraded
- **WHEN** an older descpy uses its storage
- **THEN** it reports a storage failure, and the database is unchanged

### Requirement: Share the database between sidecars
Several sidecars SHALL be able to use the same database at the same time without corrupting it or applying a migration twice. A sidecar SHALL wait up to 5 seconds for another one to finish a change before it reports a storage failure.

#### Scenario: Two sidecars start together
- **GIVEN** no database exists
- **WHEN** two sidecars first use the same data folder at the same moment
- **THEN** both succeed, and each migration was applied exactly once

#### Scenario: Another program keeps the database locked
- **GIVEN** another process holds the database locked
- **WHEN** the sidecar uses its storage for longer than it may wait
- **THEN** it reports a storage failure

### Requirement: Keep the sidecar responsive during storage work
Storage work SHALL NOT block other requests.

#### Scenario: Slow storage
- **GIVEN** a request that waits for a locked database
- **WHEN** another client calls an endpoint that does not use storage
- **THEN** that client gets its answer without waiting for the first request

### Requirement: Enforce references and undo failed work
The database SHALL enforce references between tables. When a piece of storage work fails, the sidecar SHALL undo all its changes.

#### Scenario: Reference to a missing row
- **WHEN** a row is stored that refers to a row that does not exist
- **THEN** storing fails

#### Scenario: Work fails after a change
- **WHEN** storage work changes a row and then fails
- **THEN** the change is not stored

### Requirement: Report storage failures without internal details
When storage can't be created, opened, upgraded, read or written, the API SHALL respond `503` with a `detail` that does not contain database text, SQL or file paths. The sidecar log SHALL contain the technical cause.

#### Scenario: Data folder can't be written
- **GIVEN** the sidecar can't create or write its data folder
- **WHEN** a request needs storage
- **THEN** the API responds `503`, and `detail` contains neither the folder nor the cause

#### Scenario: Database file is damaged
- **GIVEN** `descpy.db` is not a valid database
- **WHEN** a request needs storage
- **THEN** the API responds `503`, the file is not changed, and the log names the cause
