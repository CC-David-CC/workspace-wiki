"""Exercise the signed Files contracts on a private database. All fixture writes roll back."""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
import secrets
import time
from uuid import uuid4

import psycopg


def verify(database, projects, generated=False):
    if not database.startswith('webos_qa_wiki_'):
        raise ValueError('A private Wiki qualification database is required')
    checks = []
    result = {}
    with psycopg.connect(dbname=database) as db:
        sql = db.execute
        epochs = sql('SELECT t.epoch::text,a.epoch::text FROM webos_files.tree_authority t CROSS JOIN webos_files.admission_authority a').fetchone()

        def account(admitted):
            owner, session = 'user:' + str(uuid4()), str(uuid4())
            x, y = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            sql('INSERT INTO webos_identity.account(subject,username,password_hash,created) VALUES(%s,%s,%s,1)',
                (owner, 'qawiki' + uuid4().hex[:12], 'unusable'))
            sql('INSERT INTO webos_identity.registered_session VALUES(%s,%s,%s,0,%s,%s,%s)',
                (secrets.token_urlsafe(32), session, owner, int(time.time()) + 600, x, y))
            if admitted:
                sql("INSERT INTO webos_files.app_preview VALUES('workspace-wiki',%s)", (owner,))
            return (owner, session, x, y, *epochs)

        @contextmanager
        def actor(identity):
            with db.transaction():
                sql('SET LOCAL ROLE webos_live_files')
                assert sql('SELECT rolsuper,rolbypassrls FROM pg_roles WHERE rolname=current_user').fetchone() == (False, False)
                for key, value in zip(('subject','session','key_x','key_y','tree_epoch','admission_epoch'), identity, strict=True):
                    sql('SELECT set_config(%s,%s,true)', ('webos_files.'+key, value))
                if sql('SELECT webos_files.open_home()').fetchone() == ('pending',):
                    sql("SELECT webos_files.finish_tree_home(ARRAY['Documents'])")
                yield
                sql('RESET ROLE')

        def deny(label, states, operation):
            try:
                with db.transaction():
                    operation()
            except psycopg.Error as error:
                if error.sqlstate not in states:
                    raise
            else:
                raise AssertionError(label)
            checks.append(label)

        def save(path, doc, previous=None):
            data=json.dumps(doc,ensure_ascii=False).encode()
            return sql('SELECT * FROM webos_files.accept_file(%s,%s,%s,%s,%s)', (
                [path], previous[2] if previous else None, data, sha256(data).hexdigest(),
                f'{previous[0]}.{previous[1]}' if previous else None)).fetchone()

        def open_file(path, rev):
            model=json.loads(sql('SELECT webos_wiki.open_native(%s,%s,%s)',([path],*rev[:2])).fetchone()[0])
            if generated:
                rendered,=sql('SELECT webos_files.open_generated(%s,%s,%s)',([path],*rev[:2])).fetchone()
                assert rendered is not None and sha256(rendered).hexdigest()==rev[2]
                assert json.loads(rendered)==model
            return model

        manager, worker, ordinary = [account(admitted) for admitted in (True,True,False)]
        filename='Receiving.workspacewiki'
        for identity, label in ((manager,'manager'),(worker,'worker')):
            with actor(identity):
                current=None
                for key, doc in projects.items():
                    current=save(filename,doc,current)
                    rebuilt=open_file(filename,current)
                    assert rebuilt==doc
                    checks.append(label+' reopened '+key+' from normalized facts')
                    if label=='manager':
                        result[key]=rebuilt
                current_bytes=open_file(filename,current)
                for name in ('page','member','run_attribute','message','selected_option'):
                    deny('Private '+name+' rows deny direct read for '+label,['42501'],lambda:sql('SELECT * FROM webos_wiki.'+name))
                deny('Internal reconstruction denies runtime invocation for '+label,['42501'],lambda:sql('SELECT webos_wiki.export_native(1)'))
                if label=='manager':
                    manager_revision=current
                else:
                    assert current[0]!=manager_revision[0]
                    deny('Known foreign item cannot open at the same path',['WF409','42501'],lambda:open_file(filename,manager_revision))
                conflicting=list(current)
                conflicting[1]-=1
                deny('Stale save leaves accepted copy intact for '+label,['WF409'],lambda:save(filename,projects['opening'],conflicting))
                assert open_file(filename,current)==current_bytes
        with actor(ordinary):
            deny('Ordinary signed-in account cannot save a Wiki',['42501'],lambda:save(filename,projects['opening']))

        def mutate(label,fn):
            doc=deepcopy(projects['rich'])
            tree=next(f for f in doc['files'] if f['path']=='tree.ywk')['pages']
            body=next(f for f in doc['files'] if any(b.get('table') for b in f.get('blocks',[])))
            table=next(b['table'] for b in body['blocks'] if 'table' in b)
            catalog=next(f['database'] for f in doc['files'] if f.get('database'))
            threads=next(f['threads'] for f in doc['files'] if 'threads' in f)
            fn(doc,tree,body,table,catalog,threads)
            deny(label,['22023'],lambda:save('Invalid.workspacewiki',doc))

        with actor(manager):
            mutate('Reject wrong app',lambda d,*_: d.update(app='records'))
            mutate('Reject unknown schema',lambda d,*_: d.update(version=12))
            mutate('Reject missing tree',lambda d,*_: d.update(files=[f for f in d['files'] if f['path']!='tree.ywk']))
            mutate('Reject duplicate member',lambda d,*_: d['files'].append(d['files'][0]))
            mutate('Reject parent cycle',lambda d,p,*_: p[0].update(parent=p[0]['id']))
            mutate('Reject missing parent',lambda d,p,*_: p[0].update(parent='missing'))
            mutate('Reject duplicate page',lambda d,p,*_: p.append(p[0]))
            mutate('Reject wrong page flag type',lambda d,p,*_: p[0].update(locked='yes'))
            mutate('Reject wrong page member',lambda d,p,b,*_: b.update(path='pages/missing.ywk'))
            mutate('Reject malformed run',lambda d,p,b,*_: b['blocks'][0].update(delta=[{'insert':3}]))
            mutate('Reject a missing image',lambda d,*_: d.update(files=[f for f in d['files'] if not f['path'].startswith('assets/')]))
            mutate('Reject a mismatched digest',lambda d,*_: next(f for f in d['files'] if f['path'].startswith('assets/')).update(data='AA=='))
            mutate('Reject unknown favorite',lambda d,*_: d['favorites'].append({'space':'personal','page':'missing'}))
            mutate('Reject duplicate table column',lambda d,p,b,t,*_: t['colIds'].append(t['colIds'][0]))
            mutate('Reject an extra cell beyond the columns',lambda d,p,b,t,*_: t['rows'][0].append('extra'))
            mutate('Reject a value addressed to an unknown property',lambda d,p,b,t,c,*_: c['rows'][0]['values'].update(missing='wrong'))
            mutate('Reject duplicate view identifiers',lambda d,p,b,t,c,*_: c['views'].append(c['views'][0]))
            mutate('Reject a duplicate thread message',lambda d,p,b,t,c,threads: threads[0]['messages'].append(threads[0]['messages'][0]))
            assert open_file(filename,manager_revision)==projects[next(reversed(projects))]
            deny('Rejected writes create no item',['WF404'],lambda:sql('SELECT * FROM webos_files.file_info(%s)',(['Invalid.workspacewiki'],)))
        sql("DELETE FROM webos_files.app_preview WHERE app='workspace-wiki' AND subject=%s",(manager[0],))
        with actor(manager):
            deny('Revocation denies exact retry',['42501'],lambda:save(filename,projects[next(reversed(projects))],manager_revision))
            deny('Revocation denies native open',['42501'],lambda:open_file(filename,manager_revision))
        if generated:
            revisions, generated_count=sql("""SELECT count(*),count(*) FILTER(WHERE r.codec='workspace-wiki/2-json-1'
                AND r.opaque_digest IS NULL AND NOT EXISTS(SELECT FROM webos_files.content c WHERE c.digest=r.digest))
                FROM webos_files.revision r WHERE (r.subject,r.id)=(%s,%s)""",(manager[0],manager_revision[0])).fetchone()
            assert revisions==generated_count==len(projects)
            checks.append('Signed-in editions reconstruct without serialized project blobs')
        db.rollback()
    return {'checks':checks,'reconstructed':result}
