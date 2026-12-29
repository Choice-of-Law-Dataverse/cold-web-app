# Database roles

Each part of CoLD connects to PostgreSQL with a role that can do only its own job. The main database
holds the NocoDB tables and the views the API reads; the suggestions database holds submissions
awaiting moderation. Both are on the same server, so they share roles.

| Role               | Variable                                                               | Access                                                                                 |
| ------------------ | ---------------------------------------------------------------------- | -------------------------------------------------------------------------------------- |
| `cold_read`        | `SQL_CONN_STRING`                                                      | Reads the published tables and views. Cannot read NocoDB's own accounts and tokens.    |
| `cold_moderation`  | `MODERATION_SQL_CONN_STRING`                                           | Adds approved suggestions to the main database. Cannot change or delete a record.      |
| `cold_suggestions` | `SUGGESTIONS_SQL_CONN_STRING`                                          | Reads and writes submissions. Deletes only case analyses.                              |
| `cold_migrations`  | `MIGRATIONS_SQL_CONN_STRING`, `SUGGESTIONS_MIGRATIONS_SQL_CONN_STRING` | Owns the views, functions and suggestion tables. Only a developer running a migration. |

`cold_moderation` exists because approving a suggested instrument, court decision or publication
inserts it straight into the main database. Without it, `SQL_CONN_STRING` could not be read-only.

`cold_read` can read the NocoDB tables behind the views as well, because `get_entity_detail` and
`entity_has_theme` query them with the caller's privileges. Treat its password as access to every
column of those tables, including ones the site does not show.

NocoDB keeps the administrator role, because it creates and alters its own tables. That role can
manage the four above, so these roles limit what a compromised API can do, not a compromised NocoDB.

## Set up

Only a developer runs these steps, because there is no staging database. Release the backend first:
earlier versions send approvals through `SQL_CONN_STRING`, which is about to become read-only.

1. Connect as the current administrator, which owns the tables, and run each file against the
   database it names. Each file is one transaction that checks the resulting privileges and changes
   nothing if they are wrong. All three can be run again.

   ```bash
   psql "$ADMIN_MAIN_URL" -v ON_ERROR_STOP=1 -f scripts/db-roles/roles.sql
   psql "$ADMIN_MAIN_URL" -v ON_ERROR_STOP=1 -f scripts/db-roles/main.sql
   psql "$ADMIN_SUGGESTIONS_URL" -v ON_ERROR_STOP=1 -f scripts/db-roles/suggestions.sql
   ```

2. The roles cannot sign in until they have a password. Generate one for each with
   `openssl rand -hex 32`, and set it with `\password cold_read` inside `psql`, which sends only a
   hash.

3. As the administrator, confirm that the scheduled refresh still works now that the views have a new
   owner: `SELECT data_views.refresh_all_materialized_views();`

4. Store the three application connection strings as Container App secrets rather than plain
   variables, which anyone who can view the app can read. In `bash`:

   ```bash
   read -rs READ_URL
   read -rs MODERATION_URL
   read -rs SUGGESTIONS_URL
   az containerapp secret set --name cold-backend --resource-group cold --secrets \
     sql-read="$READ_URL" sql-moderation="$MODERATION_URL" sql-suggestions="$SUGGESTIONS_URL"
   az containerapp update --name cold-backend --resource-group cold --set-env-vars \
     SQL_CONN_STRING=secretref:sql-read \
     MODERATION_SQL_CONN_STRING=secretref:sql-moderation \
     SUGGESTIONS_SQL_CONN_STRING=secretref:sql-suggestions
   ```

5. Check the site: open the homepage, a search and a record, submit a suggestion, and approve a
   genuine pending instrument or publication. Approvals write to production, so do not invent one.

6. Set the `SQL_CONN_STRING` GitHub Actions secret to the `cold_read` connection, delete the
   `SUGGESTIONS_SQL_CONN_STRING` secret, and update every local `backend/.env`.

7. Change the administrator password, which the steps above replaced everywhere except NocoDB. Update
   `NC_DB` and `DATABASE_URL` of the `cold-nocodb` app in the same sitting, as Container App secrets like those in step 4.

To go back, restore the previous connection strings. The administrator is a member of
`cold_migrations`, so it can still use everything that role now owns.

## Run a migration

Export the connection string for that one shell. The `make` targets ignore `.env`, so an application
connection or a leftover value is never used by accident.

```bash
read -rs MIGRATIONS_SQL_CONN_STRING && export MIGRATIONS_SQL_CONN_STRING
make -C backend migrate-views
```

New views are readable by `cold_read`, and new suggestion tables are usable by `cold_suggestions`,
without further grants. If an approval has to write to another table, add it to `main.sql` and run
that file again.
