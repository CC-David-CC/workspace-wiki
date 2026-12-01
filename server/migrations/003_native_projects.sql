BEGIN;
CREATE FUNCTION webos_wiki.export_member(s bigint, member_path text) RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('path',member_path) || CASE
    WHEN member_path='tree.ywk' THEN jsonb_build_object('pages',(SELECT coalesce(jsonb_agg(
        jsonb_build_object('id',id,'title',title,'kind',kind,'order',sort_key,'parent',parent)||settings ORDER BY pos),'[]')
        FROM webos_wiki.page WHERE snapshot=s))
    WHEN member_path LIKE 'assets/%' THEN (SELECT jsonb_build_object('data',replace(encode(c.bytes,'base64'),chr(10),''))
        FROM webos_wiki.asset a JOIN webos_files.content c USING(digest) WHERE a.snapshot=s AND a.path=member_path)
    WHEN member_path LIKE '%.c.ywk' THEN webos_wiki.export_threads(s,member_path)
    ELSE coalesce(webos_wiki.export_catalog(s,member_path),'{}') || jsonb_build_object('blocks',(SELECT coalesce(jsonb_agg(b.settings||coalesce(webos_wiki.export_table(s,b.path,b.id),'{}')||jsonb_build_object(
        'id',b.id,'order',b.sort_key,'type',b.kind,'indent',b.indent,'delta',(
        SELECT coalesce(jsonb_agg(jsonb_build_object('insert',t.content) ||
           coalesce((SELECT jsonb_build_object('attributes',jsonb_object_agg(a.name,a.value)) FROM webos_wiki.run_attribute a
             WHERE (a.snapshot,a.path,a.block,a.run)=(s,b.path,b.id,t.pos) HAVING count(*)>0),'{}') ORDER BY t.pos),'[]')
        FROM webos_wiki.text_run t WHERE (t.snapshot,t.path,t.block)=(s,b.path,b.id)
        )) ORDER BY b.pos),'[]') FROM webos_wiki.block b WHERE (b.snapshot,b.path)=(s,member_path))) END;
$$;
CREATE FUNCTION webos_wiki.export_native(s bigint) RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('app','workspace-wiki','version',2,'id',k.project,
        'files',(SELECT jsonb_agg(webos_wiki.export_member(s,path) ORDER BY pos) FROM webos_wiki.member WHERE snapshot=s),
        'favorites',(SELECT coalesce(jsonb_agg(jsonb_build_object('space','personal','page',page) ORDER BY pos),'[]') FROM webos_wiki.favorite WHERE snapshot=s))
      FROM webos_wiki.snapshot k WHERE snapshot=s;
$$;
CREATE FUNCTION webos_wiki.import_native(who text,file_id uuid,edition bigint) RETURNS bigint
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE s bigint; doc jsonb; roots jsonb; f record; p text; bytes bytea; tree_size integer;
BEGIN
    SELECT k.snapshot INTO s FROM webos_wiki.snapshot k WHERE (k.subject,k.item,k.ordinal)=(who,file_id,edition);
    IF s IS NOT NULL THEN RETURN s; END IF;
    SELECT convert_from(c.bytes,'UTF8')::jsonb INTO STRICT doc FROM webos_files.revision r JOIN webos_files.content c USING(digest)
        WHERE (r.subject,r.id,r.ordinal)=(who,file_id,edition);
    IF (doc->>'app',doc->'version',jsonb_typeof(doc->'id'),jsonb_typeof(doc->'files'),jsonb_typeof(doc->'favorites'))
        IS DISTINCT FROM ('workspace-wiki'::text,'2'::jsonb,'string'::text,'array'::text,'array'::text) THEN
        RAISE EXCEPTION 'Expected an editable Workspace Wiki project' USING ERRCODE='22023';
    END IF;
    SELECT value->'pages' INTO STRICT roots FROM jsonb_array_elements(doc->'files') WHERE value->>'path'='tree.ywk';
    tree_size:=jsonb_array_length(roots);
    INSERT INTO webos_wiki.snapshot(subject,item,ordinal,project) VALUES(who,file_id,edition,doc->>'id') RETURNING snapshot INTO s;
    INSERT INTO webos_wiki.page(snapshot,id,pos,parent,title,kind,sort_key,settings)
        SELECT s,v->>'id',n,v->>'parent',v->>'title',v->>'kind',v->>'order',v-ARRAY['id','parent','title','kind','order']
        FROM jsonb_array_elements(roots) WITH ORDINALITY entries(v,n);
    IF (WITH RECURSIVE reachable(id) AS (
        SELECT id FROM webos_wiki.page WHERE snapshot=s AND parent IS NULL UNION ALL
        SELECT p.id FROM webos_wiki.page p JOIN reachable r ON p.parent=r.id WHERE p.snapshot=s)
        SELECT count(*) FROM reachable)<>tree_size THEN
        RAISE EXCEPTION 'Page tree must be rooted' USING ERRCODE='22023';
    END IF;
    INSERT INTO webos_wiki.favorite SELECT s,v->>'page',n FROM jsonb_array_elements(doc->'favorites') WITH ORDINALITY a(v,n);
    FOR f IN SELECT v,n FROM jsonb_array_elements(doc->'files') WITH ORDINALITY a(v,n) LOOP
        p:=f.v->>'path';
        INSERT INTO webos_wiki.member(snapshot,path,pos) VALUES(s,p,f.n);
        IF p='tree.ywk' THEN CONTINUE;
        ELSIF p LIKE 'assets/%' THEN
            bytes:=decode(f.v->>'data','base64');
            IF substring(p FROM 8) IS DISTINCT FROM encode(sha256(bytes),'hex') THEN
                RAISE EXCEPTION 'Wiki attachment digest differs' USING ERRCODE='22023';
            END IF;
            INSERT INTO webos_files.content(bytes) VALUES(bytes) ON CONFLICT(digest) DO NOTHING;
            INSERT INTO webos_wiki.asset(snapshot,digest) VALUES(s,substring(p FROM 8));
        ELSE
            INSERT INTO webos_wiki.block(snapshot,path,id,pos,sort_key,kind,indent,settings)
                SELECT s,p,b->>'id',n,b->>'order',b->>'type',(b->>'indent')::integer,b-ARRAY['id','order','type','indent','delta','table']
                FROM jsonb_array_elements(f.v->'blocks') WITH ORDINALITY blocks(b,n);
            INSERT INTO webos_wiki.text_run SELECT s,p,b->>'id',n,r->>'insert' FROM jsonb_array_elements(f.v->'blocks') b
                CROSS JOIN LATERAL jsonb_array_elements(b->'delta') WITH ORDINALITY runs(r,n);
            INSERT INTO webos_wiki.run_attribute SELECT s,p,b->>'id',n,a.key,a.value FROM jsonb_array_elements(f.v->'blocks') b
                CROSS JOIN LATERAL jsonb_array_elements(b->'delta') WITH ORDINALITY runs(r,n)
                CROSS JOIN LATERAL jsonb_each(r->'attributes') a;
            PERFORM webos_wiki.import_details(s,p,f.v);
        END IF;
    END LOOP;
    IF EXISTS (SELECT FROM (SELECT settings#>>'{cover,asset}' AS digest FROM webos_wiki.page WHERE snapshot=s
             UNION SELECT settings->>'asset' FROM webos_wiki.block WHERE snapshot=s) needed
        WHERE digest IS NOT NULL AND NOT EXISTS(SELECT FROM webos_wiki.asset a WHERE a.snapshot=s AND a.digest=needed.digest)) THEN
        RAISE EXCEPTION 'Referenced Wiki image is missing' USING ERRCODE='22023';
    END IF;
    IF webos_wiki.export_native(s) IS DISTINCT FROM doc THEN
        RAISE EXCEPTION 'Unsupported or malformed Wiki facts' USING ERRCODE='22023';
    END IF;
    RETURN s;
END;
$$;
DO $$
DECLARE rel regclass;
BEGIN
    FOR rel IN SELECT oid::regclass FROM pg_class WHERE relnamespace='webos_wiki'::regnamespace AND relkind='r' LOOP
        EXECUTE format('ALTER TABLE %s ENABLE ROW LEVEL SECURITY',rel);
    END LOOP;
END;
$$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA webos_wiki FROM PUBLIC;
COMMIT;
