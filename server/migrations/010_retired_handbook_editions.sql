BEGIN;

-- A publication pins the complete accepted handbook edition through its
-- existing page key, even after the owner's file and team listing are gone.
CREATE VIEW webos_wiki.receipt_editions AS
SELECT s.subject,s.item,s.ordinal FROM webos_wiki.snapshot s
WHERE EXISTS(SELECT FROM webos_wiki.publication p WHERE p.snapshot=s.snapshot);
REVOKE ALL ON webos_wiki.receipt_editions FROM PUBLIC;

CREATE FUNCTION webos_wiki.purge_editions(editions bigint[]) RETURNS text[]
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE digests text[];
BEGIN
    SELECT array_agg(DISTINCT digest) INTO digests FROM webos_wiki.asset WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.selected_option WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.catalog_value WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.catalog_row WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.property_option WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.property WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.view_sort WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.view_filter WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.hidden_column WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.column_width WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.catalog_view WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.catalog WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.table_cell WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.table_row WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.table_column WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.inline_table WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.run_attribute WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.text_run WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.block WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.message WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.thread WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.asset WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.favorite WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.member WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.page WHERE snapshot=ANY(editions);
    DELETE FROM webos_wiki.snapshot WHERE snapshot=ANY(editions);
    RETURN digests;
END;
$$;

CREATE FUNCTION webos_wiki.purge_private_project(who text, file_id uuid) RETURNS text[]
LANGUAGE sql SET search_path=pg_catalog AS $$
    SELECT webos_wiki.purge_editions(array_agg(snapshot))
    FROM webos_wiki.snapshot WHERE (subject,item)=(who,file_id);
$$;

CREATE FUNCTION webos_wiki.purge_unreferenced_editions(who text, file_id uuid, protected bigint[])
RETURNS TABLE(ordinals bigint[], attachments text[], pending boolean)
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE editions bigint[];
BEGIN
    SELECT array_agg(r.ordinal) FILTER (WHERE s.snapshot IS NOT NULL AND NOT kept),
           array_agg(s.snapshot) FILTER (WHERE s.snapshot IS NOT NULL AND NOT kept),
           coalesce(bool_or(s.snapshot IS NULL AND NOT kept),false)
    INTO ordinals,editions,pending
    FROM webos_files.revision r
    LEFT JOIN webos_wiki.snapshot s ON (s.subject,s.item,s.ordinal)=(r.subject,r.id,r.ordinal)
    CROSS JOIN LATERAL (SELECT r.ordinal=ANY(protected) AS kept) scope
    WHERE (r.subject,r.id)=(who,file_id);
    attachments:=webos_wiki.purge_editions(editions);
    RETURN NEXT;
END;
$$;

REVOKE ALL ON FUNCTION webos_wiki.purge_editions(bigint[]),webos_wiki.purge_private_project(text,uuid),
    webos_wiki.purge_unreferenced_editions(text,uuid,bigint[]) FROM PUBLIC;
INSERT INTO webos_files.private_project_cleanup(app,function_schema,function_name,edition_function,receipt_editions)
VALUES('workspace-wiki','webos_wiki','purge_private_project','purge_unreferenced_editions','webos_wiki.receipt_editions');

COMMIT;
