BEGIN;
CREATE TABLE webos_wiki.inline_table (
    snapshot bigint, path text COLLATE "C", block webos_wiki.local_id, header boolean NOT NULL,
    PRIMARY KEY(snapshot,path,block), FOREIGN KEY(snapshot,path,block) REFERENCES webos_wiki.block
);
CREATE TABLE webos_wiki.table_row (
    snapshot bigint, path text COLLATE "C", block webos_wiki.local_id, id webos_wiki.local_id, pos integer NOT NULL CHECK(pos>0),
    PRIMARY KEY(snapshot,path,block,id), UNIQUE(snapshot,path,block,pos), FOREIGN KEY(snapshot,path,block) REFERENCES webos_wiki.inline_table
);
CREATE TABLE webos_wiki.table_column (LIKE webos_wiki.table_row INCLUDING ALL,
    FOREIGN KEY(snapshot,path,block) REFERENCES webos_wiki.inline_table);
CREATE TABLE webos_wiki.table_cell (
    snapshot bigint, path text COLLATE "C", block webos_wiki.local_id, row_id webos_wiki.local_id, column_id webos_wiki.local_id, content text NOT NULL CHECK(content<>''),
    PRIMARY KEY(snapshot,path,block,row_id,column_id),
    FOREIGN KEY(snapshot,path,block,row_id) REFERENCES webos_wiki.table_row, FOREIGN KEY(snapshot,path,block,column_id) REFERENCES webos_wiki.table_column
);
CREATE TABLE webos_wiki.thread (
    snapshot bigint, path text COLLATE "C" CHECK(path ~ '^pages/[a-z0-9]+\.c\.ywk$'), id webos_wiki.local_id, pos integer NOT NULL CHECK(pos>0),
    metadata jsonb NOT NULL CHECK(webos_wiki.scalar_fields(metadata,ARRAY['block','quote','by','created','resolved'])),
    CHECK(webos_wiki.types_match(metadata,'{"block":"string","quote":"string","by":"string","created":"number","resolved":"boolean"}')),
    PRIMARY KEY(snapshot,path,id), UNIQUE(snapshot,path,pos), FOREIGN KEY(snapshot,path) REFERENCES webos_wiki.member
);
CREATE TABLE webos_wiki.message (
    snapshot bigint, path text COLLATE "C", thread webos_wiki.local_id, id webos_wiki.local_id, pos integer NOT NULL CHECK(pos>0),
    metadata jsonb NOT NULL CHECK(webos_wiki.scalar_fields(metadata,ARRAY['by','text','at','edited','deleted'])),
    CHECK(webos_wiki.types_match(metadata,'{"by":"string","text":"string","at":"number","edited":"number","deleted":"boolean"}')),
    PRIMARY KEY(snapshot,path,thread,id), UNIQUE(snapshot,path,thread,pos), FOREIGN KEY(snapshot,path,thread) REFERENCES webos_wiki.thread
);
CREATE TABLE webos_wiki.catalog (
    snapshot bigint, path text COLLATE "C" CHECK(path ~ '^(pages/[a-z0-9]+|history/[a-z0-9]+/[0-9]+)\.ywk$'),
    PRIMARY KEY(snapshot,path), FOREIGN KEY(snapshot,path) REFERENCES webos_wiki.member
);
CREATE TABLE webos_wiki.property (
    snapshot bigint, path text COLLATE "C", id webos_wiki.local_id, pos integer NOT NULL CHECK(pos>0), sort_key text NOT NULL,
    name text NOT NULL, kind text NOT NULL CHECK(kind IN ('title','text','number','select','multi','status','date','checkbox','url','email','phone','created','edited')),
    has_options boolean NOT NULL, PRIMARY KEY(snapshot,path,id), UNIQUE(snapshot,path,pos), FOREIGN KEY(snapshot,path) REFERENCES webos_wiki.catalog
);
CREATE TABLE webos_wiki.property_option (
    snapshot bigint, path text COLLATE "C", property webos_wiki.local_id, id webos_wiki.local_id, pos integer NOT NULL CHECK(pos>0),
    name text NOT NULL,color text NOT NULL, PRIMARY KEY(snapshot,path,property,id), UNIQUE(snapshot,path,property,pos),
    FOREIGN KEY(snapshot,path,property) REFERENCES webos_wiki.property
);
CREATE TABLE webos_wiki.catalog_view (
    snapshot bigint, path text COLLATE "C", id webos_wiki.local_id, pos integer NOT NULL CHECK(pos>0),
    settings jsonb NOT NULL CHECK(webos_wiki.scalar_fields(settings,ARRAY['order','name','type','groupBy','dateProp']) AND
        settings ?& ARRAY['order','name','type'] AND settings->>'type' IN ('table','board','list','gallery','calendar')),
    PRIMARY KEY(snapshot,path,id), UNIQUE(snapshot,path,pos), FOREIGN KEY(snapshot,path) REFERENCES webos_wiki.catalog
);
CREATE TABLE webos_wiki.view_sort (
    snapshot bigint, path text COLLATE "C", view_id webos_wiki.local_id, pos integer CHECK(pos>0),
    property webos_wiki.local_id NOT NULL, direction text NOT NULL CHECK(direction IN ('asc','desc')),
    PRIMARY KEY(snapshot,path,view_id,pos), FOREIGN KEY(snapshot,path,view_id) REFERENCES webos_wiki.catalog_view
);
CREATE TABLE webos_wiki.view_filter (
    snapshot bigint, path text COLLATE "C", view_id webos_wiki.local_id, pos integer CHECK(pos>0),
    property webos_wiki.local_id NOT NULL, operation text NOT NULL CHECK(operation IN ('contains','not_contains','is','is_not','starts','empty','not_empty','eq','neq','gt','lt','gte','lte','has','has_not','before','after','checked','unchecked')),
    operand jsonb CHECK(jsonb_typeof(operand) IN ('string','number','boolean','null')),
    PRIMARY KEY(snapshot,path,view_id,pos), FOREIGN KEY(snapshot,path,view_id) REFERENCES webos_wiki.catalog_view
);
CREATE TABLE webos_wiki.hidden_column (
    snapshot bigint, path text COLLATE "C", view_id webos_wiki.local_id, property webos_wiki.local_id, pos integer NOT NULL CHECK(pos>0),
    PRIMARY KEY(snapshot,path,view_id,property), UNIQUE(snapshot,path,view_id,pos), FOREIGN KEY(snapshot,path,view_id) REFERENCES webos_wiki.catalog_view
);
CREATE TABLE webos_wiki.column_width (
    snapshot bigint, path text COLLATE "C", view_id webos_wiki.local_id, property webos_wiki.local_id, width integer NOT NULL CHECK(width>0),
    PRIMARY KEY(snapshot,path,view_id,property), FOREIGN KEY(snapshot,path,view_id) REFERENCES webos_wiki.catalog_view
);
CREATE TABLE webos_wiki.catalog_row (
    snapshot bigint, path text COLLATE "C", id webos_wiki.local_id, pos integer NOT NULL CHECK(pos>0), sort_key text NOT NULL,
    PRIMARY KEY(snapshot,path,id), UNIQUE(snapshot,path,pos), FOREIGN KEY(snapshot,path) REFERENCES webos_wiki.catalog
);
CREATE TABLE webos_wiki.catalog_value (
    snapshot bigint, path text COLLATE "C", row_id webos_wiki.local_id, property webos_wiki.local_id,
    scalar jsonb CHECK(jsonb_typeof(scalar) IN ('number','string','boolean','null')), PRIMARY KEY(snapshot,path,row_id,property),
    FOREIGN KEY(snapshot,path,row_id) REFERENCES webos_wiki.catalog_row, FOREIGN KEY(snapshot,path,property) REFERENCES webos_wiki.property
);
CREATE TABLE webos_wiki.selected_option (
    snapshot bigint, path text COLLATE "C", row_id webos_wiki.local_id, property webos_wiki.local_id,
    pos integer CHECK(pos>0), choice webos_wiki.local_id NOT NULL,
    PRIMARY KEY(snapshot,path,row_id,property,pos), UNIQUE(snapshot,path,row_id,property,choice),
    FOREIGN KEY(snapshot,path,row_id,property) REFERENCES webos_wiki.catalog_value
);
CREATE FUNCTION webos_wiki.export_table(s bigint,p text,b text) RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('table',jsonb_build_object('header',t.header,
       'rowIds',(SELECT coalesce(jsonb_agg(id ORDER BY pos),'[]') FROM webos_wiki.table_row WHERE (snapshot,path,block)=(s,p,b)),
       'colIds',(SELECT coalesce(jsonb_agg(id ORDER BY pos),'[]') FROM webos_wiki.table_column WHERE (snapshot,path,block)=(s,p,b)),
       'rows',(SELECT coalesce(jsonb_agg((SELECT coalesce(jsonb_agg(coalesce(v.content,'') ORDER BY c.pos),'[]')
         FROM webos_wiki.table_column c LEFT JOIN webos_wiki.table_cell v ON (v.snapshot,v.path,v.block,v.row_id,v.column_id)=(s,p,b,r.id,c.id)
         WHERE (c.snapshot,c.path,c.block)=(s,p,b)) ORDER BY r.pos),'[]') FROM webos_wiki.table_row r WHERE (r.snapshot,r.path,r.block)=(s,p,b))))
    FROM webos_wiki.inline_table t WHERE (t.snapshot,t.path,t.block)=(s,p,b);
$$;
CREATE FUNCTION webos_wiki.export_threads(s bigint,p text) RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('threads',coalesce(jsonb_agg(t.metadata||jsonb_build_object('id',t.id,'messages',
       (SELECT coalesce(jsonb_agg(m.metadata||jsonb_build_object('id',m.id) ORDER BY m.pos),'[]')
        FROM webos_wiki.message m WHERE (m.snapshot,m.path,m.thread)=(s,p,t.id))) ORDER BY t.pos),'[]'))
    FROM webos_wiki.thread t WHERE (t.snapshot,t.path)=(s,p);
$$;
CREATE FUNCTION webos_wiki.export_catalog(s bigint,p text) RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT jsonb_build_object('database',jsonb_build_object(
       'props',(SELECT coalesce(jsonb_agg(jsonb_build_object('id',a.id,'order',a.sort_key,'name',a.name,'type',a.kind)||
         CASE WHEN a.has_options THEN jsonb_build_object('options',(SELECT coalesce(jsonb_agg(jsonb_build_object('id',o.id,'name',o.name,'color',o.color) ORDER BY o.pos),'[]')
             FROM webos_wiki.property_option o WHERE (o.snapshot,o.path,o.property)=(s,p,a.id))) ELSE '{}'::jsonb END ORDER BY a.pos),'[]')
         FROM webos_wiki.property a WHERE (a.snapshot,a.path)=(s,p)),
       'views',(SELECT coalesce(jsonb_agg(v.settings||jsonb_build_object('id',v.id,
         'sorts',(SELECT coalesce(jsonb_agg(jsonb_build_object('prop',property,'dir',direction) ORDER BY pos),'[]') FROM webos_wiki.view_sort WHERE (snapshot,path,view_id)=(s,p,v.id)),
         'filters',(SELECT coalesce(jsonb_agg(jsonb_build_object('prop',property,'op',operation)||CASE WHEN operand IS NULL THEN '{}'::jsonb ELSE jsonb_build_object('value',operand) END ORDER BY pos),'[]') FROM webos_wiki.view_filter WHERE (snapshot,path,view_id)=(s,p,v.id)),
         'hidden',(SELECT coalesce(jsonb_agg(property ORDER BY pos),'[]') FROM webos_wiki.hidden_column WHERE (snapshot,path,view_id)=(s,p,v.id)),
         'widths',(SELECT coalesce(jsonb_object_agg(property,width),'{}') FROM webos_wiki.column_width WHERE (snapshot,path,view_id)=(s,p,v.id))
         ) ORDER BY v.pos),'[]') FROM webos_wiki.catalog_view v WHERE (v.snapshot,v.path)=(s,p)),
       'rows',(SELECT coalesce(jsonb_agg(jsonb_build_object('id',r.id,'order',r.sort_key,'values',
         (SELECT coalesce(jsonb_object_agg(a.property,coalesce(a.scalar,(SELECT coalesce(jsonb_agg(choice ORDER BY pos),'[]')
            FROM webos_wiki.selected_option WHERE (snapshot,path,row_id,property)=(s,p,r.id,a.property)))),'{}')
          FROM webos_wiki.catalog_value a WHERE (a.snapshot,a.path,a.row_id)=(s,p,r.id))) ORDER BY r.pos),'[]')
         FROM webos_wiki.catalog_row r WHERE (r.snapshot,r.path)=(s,p))))
    FROM webos_wiki.catalog WHERE (snapshot,path)=(s,p);
$$;
CREATE FUNCTION webos_wiki.import_details(s bigint,p text,f jsonb) RETURNS void
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE b jsonb; t jsonb; bid text; d jsonb:=f->'database'; v jsonb; k text;
BEGIN
    IF p LIKE '%.c.ywk' THEN
        INSERT INTO webos_wiki.thread SELECT s,p,x->>'id',n,x-ARRAY['id','messages'] FROM jsonb_array_elements(f->'threads') WITH ORDINALITY a(x,n);
        INSERT INTO webos_wiki.message SELECT s,p,x->>'id',m->>'id',n,m-'id' FROM jsonb_array_elements(f->'threads') x,
             LATERAL jsonb_array_elements(x->'messages') WITH ORDINALITY a(m,n);
        RETURN;
    END IF;
    FOR b IN SELECT value FROM jsonb_array_elements(f->'blocks') WHERE value ? 'table' LOOP
        bid:=b->>'id'; t:=b->'table';
        IF b->>'type'<>'table' THEN RAISE EXCEPTION 'Only a table block has cells' USING ERRCODE='22023'; END IF;
        INSERT INTO webos_wiki.inline_table VALUES(s,p,bid,(t->>'header')::boolean);
        INSERT INTO webos_wiki.table_row SELECT s,p,bid,x,n FROM jsonb_array_elements_text(t->'rowIds') WITH ORDINALITY a(x,n);
        INSERT INTO webos_wiki.table_column SELECT s,p,bid,x,n FROM jsonb_array_elements_text(t->'colIds') WITH ORDINALITY a(x,n);
        INSERT INTO webos_wiki.table_cell SELECT s,p,bid,r.id,c.id,cell FROM jsonb_array_elements(t->'rows') WITH ORDINALITY a(row,rn)
          CROSS JOIN LATERAL jsonb_array_elements_text(row) WITH ORDINALITY bcell(cell,cn)
          JOIN webos_wiki.table_row r ON (r.snapshot,r.path,r.block,r.pos)=(s,p,bid,rn)
          JOIN webos_wiki.table_column c ON (c.snapshot,c.path,c.block,c.pos)=(s,p,bid,cn) WHERE cell<>'';
    END LOOP;
    IF d IS NULL THEN RETURN; END IF;
    INSERT INTO webos_wiki.catalog VALUES(s,p);
    INSERT INTO webos_wiki.property SELECT s,p,x->>'id',n,x->>'order',x->>'name',x->>'type',x ? 'options'
        FROM jsonb_array_elements(d->'props') WITH ORDINALITY a(x,n);
    INSERT INTO webos_wiki.property_option SELECT s,p,x->>'id',o->>'id',n,o->>'name',o->>'color'
        FROM jsonb_array_elements(d->'props') x, LATERAL jsonb_array_elements(x->'options') WITH ORDINALITY a(o,n);
    INSERT INTO webos_wiki.catalog_view SELECT s,p,x->>'id',n,x-ARRAY['id','sorts','filters','hidden','widths']
        FROM jsonb_array_elements(d->'views') WITH ORDINALITY a(x,n);
    FOR v IN SELECT value FROM jsonb_array_elements(d->'views') LOOP
        k:=v->>'id';
        INSERT INTO webos_wiki.view_sort SELECT s,p,k,n,x->>'prop',x->>'dir' FROM jsonb_array_elements(v->'sorts') WITH ORDINALITY a(x,n);
        INSERT INTO webos_wiki.view_filter SELECT s,p,k,n,x->>'prop',x->>'op',x->'value' FROM jsonb_array_elements(v->'filters') WITH ORDINALITY a(x,n);
        INSERT INTO webos_wiki.hidden_column SELECT s,p,k,x,n FROM jsonb_array_elements_text(v->'hidden') WITH ORDINALITY a(x,n);
        INSERT INTO webos_wiki.column_width SELECT s,p,k,key,value::integer FROM jsonb_each_text(v->'widths');
    END LOOP;
    INSERT INTO webos_wiki.catalog_row SELECT s,p,x->>'id',n,x->>'order' FROM jsonb_array_elements(d->'rows') WITH ORDINALITY a(x,n);
    INSERT INTO webos_wiki.catalog_value SELECT s,p,x->>'id',kval.key,CASE WHEN jsonb_typeof(kval.value)<>'array' THEN kval.value END
       FROM jsonb_array_elements(d->'rows') x CROSS JOIN LATERAL jsonb_each(x->'values') kval;
    INSERT INTO webos_wiki.selected_option SELECT s,p,x->>'id',kval.key,n,opt
       FROM jsonb_array_elements(d->'rows') x CROSS JOIN LATERAL jsonb_each(x->'values') kval
       CROSS JOIN LATERAL jsonb_array_elements_text(CASE WHEN jsonb_typeof(kval.value)='array' THEN kval.value ELSE '[]' END) WITH ORDINALITY a(opt,n);
END;
$$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA webos_wiki FROM PUBLIC;
COMMIT;
