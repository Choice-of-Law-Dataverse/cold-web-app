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

Only a developer runs these steps, because there is no staging database. Run them from the
repository root in one `bash` session, because later steps reuse its variables. `backend/.env` must
still hold the administrator's connection strings.

Paste one line at a time, except for commands continued with `\`. Several lines wait for a password, and
would take the next pasted line as the answer.

1. Create the roles and their permissions. Each file is one transaction that changes nothing if the
   resulting privileges are wrong, and each can be run again. The site keeps using the administrator
   until step 6.

   ```bash
   source backend/.env
   ADMIN_MAIN="$SQL_CONN_STRING"
   ADMIN_SUGGESTIONS="$SUGGESTIONS_SQL_CONN_STRING"
   psql "$ADMIN_MAIN" -v ON_ERROR_STOP=1 -f scripts/db-roles/roles.sql -f scripts/db-roles/main.sql
   psql "$ADMIN_SUGGESTIONS" -v ON_ERROR_STOP=1 -f scripts/db-roles/suggestions.sql
   ```

2. Generate a password for each role and save all four in a password manager.

   ```bash
   for role in read moderation suggestions migrations; do echo "cold_$role $(openssl rand -hex 32)"; done
   ```

3. Open `psql "$ADMIN_MAIN"` and set them. Each `\password` asks for the password twice and sends only
   a hash. The `SELECT` confirms that the scheduled refresh works with the new owner.

   ```text
   \password cold_read
   \password cold_moderation
   \password cold_suggestions
   \password cold_migrations
   SELECT data_views.refresh_all_materialized_views();
   \q
   ```

4. Build the connection strings, pasting each password when asked.

   ```bash
   read -rsp "cold_read: " P; READ_URL="postgresql://cold_read:$P@${ADMIN_MAIN##*@}"; echo
   read -rsp "cold_moderation: " P; MODERATION_URL="postgresql://cold_moderation:$P@${ADMIN_MAIN##*@}"; echo
   read -rsp "cold_suggestions: " P; SUGGESTIONS_URL="postgresql://cold_suggestions:$P@${ADMIN_SUGGESTIONS##*@}"; echo
   ```

   Test them. The first three commands print a count, and the last must fail with
   `permission denied`.

   ```bash
   psql "$READ_URL" -c 'SELECT count(*) FROM data_views.base_jurisdictions'
   psql "$MODERATION_URL" -c 'SELECT count(*) FROM p1q5x3pj29vkrdr."Themes"'
   psql "$SUGGESTIONS_URL" -c 'SELECT count(*) FROM suggestions_literature'
   psql "$READ_URL" -c 'CREATE TABLE public.should_fail (id int)'
   ```

5. Release the backend version that reads `MODERATION_SQL_CONN_STRING`, and wait for it to deploy.
   Earlier versions send approvals through `SQL_CONN_STRING`, which the next step makes read-only.

6. Switch the API. The connection strings become Container App secrets, because anyone who can view
   the app can read a plain variable.

   ```bash
   az containerapp secret set --name cold-backend --resource-group cold --secrets \
     sql-read="$READ_URL" sql-moderation="$MODERATION_URL" sql-suggestions="$SUGGESTIONS_URL"
   az containerapp update --name cold-backend --resource-group cold --set-env-vars \
     SQL_CONN_STRING=secretref:sql-read \
     MODERATION_SQL_CONN_STRING=secretref:sql-moderation \
     SUGGESTIONS_SQL_CONN_STRING=secretref:sql-suggestions
   ```

   Open the homepage, a search and a record, submit a suggestion, and approve a genuine pending
   instrument or publication. Approvals write to production, so do not invent one. To go back:

   ```bash
   az containerapp secret set --name cold-backend --resource-group cold --secrets \
     sql-admin="$ADMIN_MAIN" sql-admin-suggestions="$ADMIN_SUGGESTIONS"
   az containerapp update --name cold-backend --resource-group cold --set-env-vars \
     SQL_CONN_STRING=secretref:sql-admin \
     MODERATION_SQL_CONN_STRING=secretref:sql-admin \
     SUGGESTIONS_SQL_CONN_STRING=secretref:sql-admin-suggestions
   ```

7. Give the pull request checks the read-only connection. Open pull requests need the new backend
   code from `main` to pass.

   ```bash
   printf '%s' "$READ_URL" | gh secret set SQL_CONN_STRING
   ```

8. In every local `backend/.env`, including the main checkout that new workspaces copy, set
   `SQL_CONN_STRING` to the `cold_read` connection and remove `SUGGESTIONS_SQL_CONN_STRING`. Browsing
   works, and submissions and approvals fail rather than reach production. Add the other two
   connections only while working on those features.

9. Change the administrator password, which is still in old settings and `.env` copies. NocoDB signs
   in with its own copy, so it is unavailable until its settings are updated. Have the new `NC_DB`
   and `DATABASE_URL` values ready, in the format the `cold-nocodb` app uses now.

   ```bash
   read -rsp "new administrator password: " P; echo
   read -rsp "new NC_DB: " NC_DB_URL; echo
   read -rsp "new DATABASE_URL: " NOCODB_URL; echo
   az postgres flexible-server update --resource-group cold --name cold-postgresql --admin-password "$P"
   az containerapp secret set --name cold-nocodb --resource-group cold --secrets \
     nc-db="$NC_DB_URL" database-url="$NOCODB_URL"
   az containerapp update --name cold-nocodb --resource-group cold --set-env-vars \
     NC_DB=secretref:nc-db DATABASE_URL=secretref:database-url
   ```

The administrator is a member of `cold_migrations`, so it can still use everything that role owns.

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
