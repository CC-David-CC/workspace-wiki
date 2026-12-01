"""Exercise Wiki working copies and authenticated contributions with the production Files role."""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
import secrets
import time
from uuid import uuid4

import psycopg


def verify(database,clean,generated=False):
    if not database.startswith('webos_qa_wiki_'):
        raise ValueError('Disposable Wiki database required')
    results=[]
    with psycopg.connect(dbname=database) as db:
        sql=db.execute
        epochs=sql('SELECT t.epoch::text,a.epoch::text FROM webos_files.tree_authority t CROSS JOIN webos_files.admission_authority a').fetchone()

        def account():
            who='user:'+str(uuid4())
            sid=str(uuid4())
            x,y=secrets.token_urlsafe(32),secrets.token_urlsafe(32)
            sql('INSERT INTO webos_identity.account(subject,username,password_hash,created) VALUES(%s,%s,%s,1)',
                (who,'qawiki'+uuid4().hex[:12],'unusable'))
            sql('INSERT INTO webos_identity.registered_session VALUES(%s,%s,%s,0,%s,%s,%s)',
                (secrets.token_urlsafe(32),sid,who,int(time.time())+600,x,y))
            sql('INSERT INTO webos_teams.enrolled VALUES(%s)',(who,))
            sql("INSERT INTO webos_files.app_preview VALUES('workspace-wiki',%s)",(who,))
            return (who,sid,x,y,*epochs)

        @contextmanager
        def session(creds):
            with db.transaction():
                sql('SET LOCAL ROLE webos_live_files')
                assert sql('SELECT rolsuper,rolbypassrls FROM pg_roles WHERE rolname=current_user').fetchone()==(False,False)
                for k,v in zip(('subject','session','key_x','key_y','tree_epoch','admission_epoch'),creds,strict=True):
                    sql('SELECT set_config(%s,%s,true)',('webos_files.'+k,v))
                if sql('SELECT webos_files.open_home()').fetchone()==('pending',):
                    sql("SELECT webos_files.finish_tree_home(ARRAY['Documents'])")
                yield
                sql('RESET ROLE')

        def one(stmt,*args):
            return sql(stmt,args).fetchone()[0]

        def deny(label,code,operation):
            try:
                with db.transaction():
                    operation()
            except psycopg.Error as err:
                if err.sqlstate!=code:
                    raise
            else:
                raise AssertionError(label)
            results.append(label)

        def info(name):
            return sql('SELECT * FROM webos_files.file_info(%s)',([name],)).fetchone()

        def token(rev):
            return f'{rev[0]}.{rev[1]}'

        def save(name,doc,prev=None):
            b=doc if isinstance(doc,bytes) else json.dumps(doc,ensure_ascii=False).encode()
            return sql("SELECT * FROM webos_files.accept_file(%s,%s,%s,%s,%s)",
                ([name],prev[2] if prev else None,b,sha256(b).hexdigest(),token(prev) if prev else None)).fetchone()

        def share(name,permission,rev):
            return one("SELECT webos_teams.share_document('workspace-wiki',%s,%s,%s,%s,%s)",team,[name],token(rev),worker[0],permission)

        def take(target,name,key):
            return one("SELECT webos_teams.take_document('workspace-wiki',%s,%s,%s,%s)",team,target,name,key)

        def submit(target,name,rev,base):
            return one("SELECT webos_teams.submit_document('workspace-wiki',%s,%s,%s,%s,%s)",team,target,[name],token(rev),token(base))

        def projects():
            return sql("SELECT name,permission FROM webos_teams.documents('workspace-wiki')").fetchall()

        def read(name,rev):
            return json.loads(one('SELECT webos_wiki.open_native(%s,%s,%s)',[name],*rev[:2]))

        manager,worker,other=account(),account(),account()
        team=uuid4()
        name='Receiving handbook.workspacewiki'
        local='Receiving working copy.workspacewiki'
        page=next(p['id'] for f in clean['files'] if f['path']=='tree.ywk' for p in f['pages'] if p['title']=='Dock checklist')
        def status(path,rev):
            return one('SELECT webos_wiki.procedure_status(%s,%s,%s)',team,[path],token(rev))
        def publish(rev,page_id=page):
            return one('SELECT webos_wiki.publish_procedure(%s,%s,%s,%s)',team,[name],token(rev),page_id)
        def acknowledge(path,rev,issue):
            return one('SELECT webos_wiki.acknowledge_procedure(%s,%s,%s,%s,%s)',team,target,[path],token(rev),issue)

        with session(manager):
            one('SELECT webos_teams.create_business(%s,%s)',team,'Fictional receiving desk')
            home=save(name,clean)
            deny('Sharing requires a current business member','42501',lambda:share(name,'read',home))
            one('SELECT webos_teams.set_worker(%s,%s,true)',team,worker[0])
            deny('Publication requires an assigned team handbook','42501',lambda:publish(home))
            target=share(name,'read',home)
            deny('An unknown page cannot be published','22023',lambda:publish(home,'nonexistent'))
            assert status(name,home)['role']=='manager' and status(name,home)['publications']==[]
            assert page in [p['page'] for p in status(name,home)['pages']]
            issue=publish(home)
            assert issue==publish(home)
        colleague=account()
        with session(manager):
            one('SELECT webos_teams.set_worker(%s,%s,true)',team,colleague[0])
            one("SELECT webos_teams.share_document('workspace-wiki',%s,%s,%s,%s,'read')",team,[name],token(home),colleague[0])
        with session(colleague):
            take(target,local,uuid4())
            colleague_file=info(local)
            colleague_at=acknowledge(local,colleague_file,issue)
        with session(other):
            assert projects()==[]
            deny('A different enrolled subject cannot take the handbook','42501',lambda:take(target,local,uuid4()))
        with session(worker):
            assert projects()==[(name,'read')]
            deny('Workers cannot publish manager procedures','42501',lambda:publish(home))
            deny('Cannot read other workers’ receipt rows directly','42501',lambda:sql('TABLE webos_wiki.acknowledgement'))
            deny('Raw team editions are private','42501',lambda:sql('TABLE webos_wiki.team_edition'))
            key=uuid4()
            item=take(target,local,key)
            assert take(target,local,key)==item
            base=info(local)
            assert base[2]==home[2] and read(local,base)==clean
            independent='Unassigned import.workspacewiki'
            imported=save(independent,clean)
            deny('Identical independent import cannot attest receipt','42501',lambda:acknowledge(independent,imported,issue))
            before=status(local,base)
            assert before['role']=='worker' and before['pages']==[] and before['publications'][0]['id']==str(issue)
            assert before['publications'][0]['receipts']==[]
            at=acknowledge(local,base,issue)
            assert at==acknowledge(local,base,issue)
            deny('A different publication ID cannot be acknowledged','WF409',lambda:acknowledge(local,base,uuid4()))
            revised=deepcopy(clean)
            next(page for file in revised['files'] if file['path']=='tree.ywk' for page in file['pages']
                 if page['title']=='Dock checklist')['title']='Evening dock checklist'
            edit=save(local,revised,base)
            assert status(local,edit)['outdated']
            deny('An edited working copy cannot acknowledge the original','WF409',lambda:acknowledge(local,edit,issue))
            deny('Read grant permits a personal edit only','42501',lambda:submit(target,local,edit,home))
        with session(manager):
            assert info(name)[2]==home[2] and read(name,home)==clean
            assert share(name,'edit',home)==target
        with session(worker):
            accepted=submit(target,local,edit,home)
            assert submit(target,local,edit,home)==accepted
        with session(manager):
            latest=info(name)
            assert token(latest)==accepted and latest[1]==2 and read(name,latest)==revised
            deny('An old manager edition cannot be published again','WF409',lambda:publish(home))
            changed_issue=publish(latest)
            assert changed_issue!=issue
        with session(worker):
            current_copy='Corrected receiving procedure.workspacewiki'
            take(target,current_copy,uuid4())
            fresh=info(current_copy)
            deny('The newer working copy cannot acknowledge the older procedure','WF409',lambda:acknowledge(current_copy,fresh,issue))
            new_at=acknowledge(current_copy,fresh,changed_issue)
            assert new_at==acknowledge(current_copy,fresh,changed_issue)
        with session(manager):
            history=status(name,latest)['publications']
            assert [p['id'] for p in history]==[str(changed_issue),str(issue)]
            assert [p['current'] for p in history]==[True,False]
            assert [p['digest'] for p in history]==[latest[2],home[2]]
            assert [a['worker'] for a in history[0]['receipts']]==[worker[0]]
            assert {a['worker'] for a in history[1]['receipts']}=={worker[0],colleague[0]}
            assert share(name,'none',latest)==target
        with session(worker):
            assert projects()==[] and read(local,edit)==revised
            deny('Withdrawal also denies worker receipt lookup','42501',lambda:status(current_copy,fresh))
            deny('An acknowledgement retry requires a current grant','42501',lambda:acknowledge(current_copy,fresh,changed_issue))
            deny('Withdrawal denies a repeated submission','42501',lambda:submit(target,local,edit,home))
            deny('Withdrawal denies a repeated copy','42501',lambda:take(target,local,key))
        assert one('SELECT actor FROM webos_files.revision WHERE (subject,id,ordinal)=(%s,%s,2)',manager[0],home[0])==worker[0]
        with session(manager):
            one('SELECT webos_teams.set_worker(%s,%s,false)',team,colleague[0])
        with session(colleague):
            deny('Membership removal denies a former reader’s known receipt','42501',lambda:status(local,colleague_file))
        assert sql('SELECT publication,worker,acknowledged_at FROM webos_wiki.acknowledgement WHERE publication IN (%s,%s) ORDER BY acknowledged_at',(issue,changed_issue)).fetchall()==[(issue,colleague[0],colleague_at),(issue,worker[0],at),(changed_issue,worker[0],new_at)]
        results.extend(['Each published page has one receipt per worker and accepted revision',
                        'Historical receipts survive the newer publication and withdrawal of the grant',
                        'Independent working copy retains the source project, tree and checkpoints',
                        'A changed revision records the contributing worker and returns the same receipt on retry',
                        'Manager and worker can reopen their own files after the grant is withdrawn'])
        if generated:
            assert one("""SELECT codec FROM webos_files.revision
                WHERE (subject,id,ordinal)=(%s,%s,2)""",manager[0],home[0])=='workspace-wiki/2-json-1'
            name='Previously published handbook.workspacewiki'
            local='Archived receiving copy.workspacewiki'
            legacy_bytes=json.dumps(clean,ensure_ascii=False,indent=2).encode()
            sql("DELETE FROM webos_files.project_extension WHERE extension='.workspacewiki'")
            with session(manager):
                previous=save(name,legacy_bytes)
                target=share(name,'edit',previous)
                previous_issue=publish(previous)
            sql("INSERT INTO webos_files.project_extension VALUES('.workspacewiki','workspace-wiki/2-json-1')")
            bytes_before=one('SELECT count(*) FROM webos_files.content')
            home_limit=one('SELECT home_bytes FROM webos_files.tree_config')
            worker_used=one('SELECT coalesce(sum(size),0) FROM webos_files.current_entry WHERE subject=%s',worker[0])
            sql('UPDATE webos_files.tree_config SET home_bytes=%s',(worker_used+previous[3]-1,))
            with session(worker):
                deny('Archived copy still enforces the worker’s byte quota','42501',lambda:take(target,local,uuid4()))
                deny('Quota denial leaves no destination','WF404',lambda:info(local))
            sql('UPDATE webos_files.tree_config SET home_bytes=%s',(home_limit,))
            with session(worker):
                deny('Archived copy cannot replace an existing working file','WF409',lambda:take(target,current_copy,uuid4()))
                request=uuid4()
                item=take(target,local,request)
                assert take(target,local,request)==item
                archived=info(local)
                assert archived[2]==previous[2] and archived[3]==len(legacy_bytes)
                assert one('SELECT webos_files.read_piece(%s,%s,%s,0,%s)',[local],*archived[:2],archived[3])==legacy_bytes
                prior_status=status(local,archived)['publications'][0]
                assert prior_status['id']==str(previous_issue) and prior_status['digest']==previous[2]
                stamp=acknowledge(local,archived,previous_issue)
                assert acknowledge(local,archived,previous_issue)==stamp
            assert one('SELECT count(*) FROM webos_files.content')==bytes_before
            with session(worker):
                proposal=save(local,revised,archived)
                new_edition=submit(target,local,proposal,previous)
                assert new_edition==f'{previous[0]}.2' and submit(target,local,proposal,previous)==new_edition
            with session(manager):
                latest=info(name)
                assert latest[2]==proposal[2] and read(name,latest)==revised
                history=status(name,latest)['publications']
                assert len(history)==1 and history[0]['digest']==previous[2] and not history[0]['current']
                assert history[0]['receipts'][0]['worker']==worker[0]
            for who,revision in ((manager[0],previous),(worker[0],archived)):
                assert one('SELECT webos_files.revision_bytes(%s,%s,%s)',who,*revision[:2])==legacy_bytes
            assert one("""SELECT codec FROM webos_files.revision
                WHERE (subject,id,ordinal)=(%s,%s,2)""",manager[0],previous[0])=='workspace-wiki/2-json-1'
            results.extend(['An archived publication is copied byte for byte with no new blob and acknowledged idempotently',
                            'The next team edit generates a new edition and preserves earlier bytes and receipts'])
        db.rollback()
    return results
