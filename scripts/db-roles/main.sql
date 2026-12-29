BEGIN;

SET LOCAL lock_timeout = '5s';

DO $$
DECLARE
    nocodb_owner name;
    owner_could_create boolean;
    version_schema name;
    item record;
BEGIN
    IF to_regclass('p1q5x3pj29vkrdr."Court_Decisions"') IS NULL OR to_regnamespace('data_views') IS NULL THEN
        RAISE EXCEPTION 'Database % is not the main CoLD database', current_database();
    END IF;

    SELECT pg_get_userbyid(relowner) INTO nocodb_owner
    FROM pg_class WHERE oid = to_regclass('p1q5x3pj29vkrdr."Court_Decisions"');

    owner_could_create := has_schema_privilege(nocodb_owner, 'public', 'CREATE');
    REVOKE CREATE ON SCHEMA public FROM PUBLIC;
    IF owner_could_create AND NOT has_schema_privilege(nocodb_owner, 'public', 'CREATE') THEN
        RAISE EXCEPTION 'NocoDB role % would lose CREATE on schema public; grant it directly first', nocodb_owner;
    END IF;

    EXECUTE format(
        'ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA p1q5x3pj29vkrdr '
        'GRANT SELECT ON TABLES TO cold_read, cold_migrations',
        nocodb_owner
    );

    SELECT n.nspname INTO version_schema
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE c.oid = to_regclass('alembic_version');
    IF version_schema IS NULL THEN
        RAISE EXCEPTION 'alembic_version is not on the search_path of %, so migrations would start over', current_user;
    END IF;
    EXECUTE format('GRANT USAGE ON SCHEMA %I TO cold_migrations', version_schema);
    EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON %I.alembic_version TO cold_migrations', version_schema);
    EXECUTE format(
        'ALTER ROLE cold_migrations IN DATABASE %I SET search_path = %s',
        current_database(), current_setting('search_path')
    );

    GRANT USAGE, CREATE ON SCHEMA data_views TO cold_migrations;
    FOR item IN
        SELECT c.oid::regclass AS relation
        FROM pg_class c
        WHERE c.relnamespace = 'data_views'::regnamespace
          AND c.relkind IN ('r', 'p', 'v', 'm')
          AND c.relowner <> 'cold_migrations'::regrole
    LOOP
        EXECUTE format('ALTER TABLE %s OWNER TO cold_migrations', item.relation);
    END LOOP;
    FOR item IN
        SELECT p.oid::regprocedure AS routine
        FROM pg_proc p
        WHERE p.pronamespace = 'data_views'::regnamespace
          AND p.proowner <> 'cold_migrations'::regrole
    LOOP
        EXECUTE format('ALTER ROUTINE %s OWNER TO cold_migrations', item.routine);
    END LOOP;
    ALTER SCHEMA data_views OWNER TO cold_migrations;
END
$$;

GRANT USAGE ON SCHEMA p1q5x3pj29vkrdr TO cold_read, cold_moderation, cold_migrations;
GRANT SELECT ON ALL TABLES IN SCHEMA p1q5x3pj29vkrdr TO cold_read, cold_migrations;

GRANT USAGE ON SCHEMA data_views TO cold_read;
GRANT SELECT ON ALL TABLES IN SCHEMA data_views TO cold_read;
ALTER DEFAULT PRIVILEGES FOR ROLE cold_migrations IN SCHEMA data_views GRANT SELECT ON TABLES TO cold_read;

GRANT SELECT, INSERT ON
    p1q5x3pj29vkrdr."Court_Decisions",
    p1q5x3pj29vkrdr."Domestic_Instruments",
    p1q5x3pj29vkrdr."Regional_Instruments",
    p1q5x3pj29vkrdr."International_Instruments",
    p1q5x3pj29vkrdr."Literature",
    p1q5x3pj29vkrdr."_nc_m2m_Jurisdictions_Court_Decisions",
    p1q5x3pj29vkrdr."_nc_m2m_Jurisdictions_Domestic_Instru",
    p1q5x3pj29vkrdr."_nc_m2m_Jurisdictions_Literature",
    p1q5x3pj29vkrdr."_nc_m2m_Domestic_Instru_Themes",
    p1q5x3pj29vkrdr."_nc_m2m_Themes_Literature"
TO cold_moderation;
GRANT SELECT ON
    p1q5x3pj29vkrdr."Jurisdictions",
    p1q5x3pj29vkrdr."Themes"
TO cold_moderation;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA p1q5x3pj29vkrdr TO cold_moderation;

DO $$
DECLARE
    problems text;
    version_table regclass := to_regclass('alembic_version');
    item record;
BEGIN
    WITH relations AS (
        SELECT c.oid, c.oid::regclass::text AS label, n.nspname IN ('data_views', 'p1q5x3pj29vkrdr') AS published
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE c.relkind IN ('r', 'p', 'v', 'm', 'f')
          AND n.nspname <> 'information_schema'
          AND n.nspname NOT LIKE 'pg\_%'
          AND NOT EXISTS (
              SELECT 1 FROM pg_depend d
              WHERE d.classid = 'pg_class'::regclass AND d.objid = c.oid AND d.deptype = 'e'
          )
    ), found AS (
        SELECT 'cold_read can write to ' || label AS problem FROM relations
        WHERE has_table_privilege('cold_read', oid, 'INSERT, UPDATE, DELETE, TRUNCATE')
        UNION ALL
        SELECT 'cold_read cannot read ' || label FROM relations
        WHERE published AND NOT has_table_privilege('cold_read', oid, 'SELECT')
        UNION ALL
        SELECT 'cold_read can read ' || label FROM relations
        WHERE NOT published AND has_table_privilege('cold_read', oid, 'SELECT')
        UNION ALL
        SELECT 'cold_read can read NocoDB accounts or credentials in ' || label FROM relations
        WHERE label ~ '(^|\.)"?nc_(users|user_refresh|api_tokens|sources|bases|integrations)'
          AND has_table_privilege('cold_read', oid, 'SELECT')
        UNION ALL
        SELECT 'cold_moderation can change or delete rows of ' || label FROM relations
        WHERE has_table_privilege('cold_moderation', oid, 'UPDATE, DELETE, TRUNCATE')
        UNION ALL
        SELECT 'cold_moderation can read ' || label FROM relations
        WHERE NOT published AND has_table_privilege('cold_moderation', oid, 'SELECT')
        UNION ALL
        SELECT format('%s can create objects in %I', r.role_name, n.nspname)
        FROM pg_namespace n CROSS JOIN (VALUES ('cold_read'), ('cold_moderation')) AS r (role_name)
        WHERE n.nspname NOT LIKE 'pg\_%' AND has_schema_privilege(r.role_name, n.oid, 'CREATE')
    )
    SELECT string_agg(problem, E'\n') INTO problems FROM found;
    IF problems IS NOT NULL THEN
        RAISE EXCEPTION E'Nothing was changed, because the privileges would be wrong:\n%', problems;
    END IF;

    SET LOCAL ROLE cold_migrations;
    IF to_regclass('alembic_version') IS DISTINCT FROM version_table THEN
        RAISE EXCEPTION 'cold_migrations resolves alembic_version differently, so migrations would start over';
    END IF;
    FOR item IN
        SELECT c.oid::regclass AS relation FROM pg_class c
        WHERE c.relnamespace = 'data_views'::regnamespace AND c.relkind IN ('v', 'm')
    LOOP
        EXECUTE format('SELECT 1 FROM %s LIMIT 0', item.relation);
    END LOOP;
    RESET ROLE;
END
$$;

COMMIT;
