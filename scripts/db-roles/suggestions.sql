BEGIN;

SET LOCAL lock_timeout = '5s';

DO $$
DECLARE
    tables constant text[] := ARRAY[
        'suggestions_generic',
        'suggestions_court_decisions',
        'suggestions_domestic_instruments',
        'suggestions_regional_instruments',
        'suggestions_international_instruments',
        'suggestions_literature',
        'suggestions_case_analyzer',
        'entity_feedback'
    ];
    table_name text;
    previous_owner name;
    owner_could_create boolean;
    version_schema name;
BEGIN
    FOREACH table_name IN ARRAY tables
    LOOP
        IF to_regclass(format('public.%I', table_name)) IS NULL THEN
            RAISE EXCEPTION 'Database % has no table public.%', current_database(), table_name;
        END IF;
    END LOOP;

    SELECT pg_get_userbyid(relowner) INTO previous_owner
    FROM pg_class WHERE oid = to_regclass('public.suggestions_case_analyzer');

    GRANT USAGE, CREATE ON SCHEMA public TO cold_migrations;
    owner_could_create := has_schema_privilege(previous_owner, 'public', 'CREATE');
    REVOKE CREATE ON SCHEMA public FROM PUBLIC;
    IF owner_could_create AND NOT has_schema_privilege(previous_owner, 'public', 'CREATE') THEN
        RAISE EXCEPTION 'Role % would lose CREATE on schema public; grant it directly first', previous_owner;
    END IF;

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

    GRANT USAGE ON SCHEMA public TO cold_suggestions;
    FOREACH table_name IN ARRAY tables
    LOOP
        EXECUTE format('ALTER TABLE public.%I OWNER TO cold_migrations', table_name);
        EXECUTE format('GRANT SELECT, INSERT, UPDATE ON public.%I TO cold_suggestions', table_name);
        EXECUTE format(
            'GRANT USAGE ON SEQUENCE %s TO cold_suggestions',
            pg_get_serial_sequence(format('public.%I', table_name), 'id')
        );
    END LOOP;
END
$$;

GRANT DELETE ON public.suggestions_case_analyzer TO cold_suggestions;

ALTER DEFAULT PRIVILEGES FOR ROLE cold_migrations IN SCHEMA public
GRANT SELECT, INSERT, UPDATE ON TABLES TO cold_suggestions;
ALTER DEFAULT PRIVILEGES FOR ROLE cold_migrations IN SCHEMA public
GRANT USAGE ON SEQUENCES TO cold_suggestions;

DO $$
DECLARE
    problems text;
    version_table regclass := to_regclass('alembic_version');
BEGIN
    WITH relations AS (
        SELECT c.oid, c.oid::regclass::text AS label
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
        SELECT format('%s can access %s', r.role_name, label) AS problem
        FROM relations CROSS JOIN (VALUES ('cold_read'), ('cold_moderation')) AS r (role_name)
        WHERE has_table_privilege(r.role_name, relations.oid, 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE')
        UNION ALL
        SELECT format('%s can create objects in %I', r.role_name, n.nspname)
        FROM pg_namespace n
        CROSS JOIN (VALUES ('cold_read'), ('cold_moderation'), ('cold_suggestions')) AS r (role_name)
        WHERE n.nspname NOT LIKE 'pg\_%' AND has_schema_privilege(r.role_name, n.oid, 'CREATE')
        UNION ALL
        SELECT 'cold_suggestions can access alembic_version'
        WHERE has_table_privilege('cold_suggestions', version_table, 'SELECT, INSERT, UPDATE, DELETE, TRUNCATE')
    )
    SELECT string_agg(problem, E'\n') INTO problems FROM found;
    IF problems IS NOT NULL THEN
        RAISE EXCEPTION E'Nothing was changed, because the privileges would be wrong:\n%', problems;
    END IF;

    SET LOCAL ROLE cold_migrations;
    IF to_regclass('alembic_version') IS DISTINCT FROM version_table THEN
        RAISE EXCEPTION 'cold_migrations resolves alembic_version differently, so migrations would start over';
    END IF;
    RESET ROLE;
END
$$;

COMMIT;
