"""Exercise Wiki working copies and authenticated contributions with the production Files role."""
from base64 import b64encode
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
import secrets
import time
from uuid import uuid4

import psycopg


def verify(database,clean,generated=False,catalog=False,*,retirement=False,migrations=(),rich=None):
    if retirement:
        expected_database,expected_count = (
            ('webos_qa_retired_surveys_package01',222) if migrations else ('webos_qa_retired_wiki_package01',224)
        )
        if database != expected_database or rich is None:
            raise ValueError('Use the isolated retirement restore and rich Wiki fixture')
    elif not database.startswith('webos_qa_wiki_'):
        raise ValueError('Disposable Wiki database required')
    results=[]
    items={}
    with psycopg.connect(dbname=database) as db:
        sql=db.execute
        if retirement:
            assert sql('SELECT count(*) FROM webos_release.migration').fetchone() == (expected_count,)
            sql("SET LOCAL statement_timeout='45s'")
            sql('SET LOCAL ROLE webos_live_migrator')
            for migration in migrations:
                sql(migration)
            sql('RESET ROLE')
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
        def session(creds,ready=True):
            with db.transaction():
                sql('SET LOCAL ROLE webos_live_files')
                assert sql('SELECT rolsuper,rolbypassrls FROM pg_roles WHERE rolname=current_user').fetchone()==(False,False)
                for k,v in zip(('subject','session','key_x','key_y','tree_epoch','admission_epoch'),creds,strict=True):
                    sql('SELECT set_config(%s,%s,true)',('webos_files.'+k,v))
                if ready and sql('SELECT webos_files.open_home()').fetchone()==('pending',):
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
            if catalog:
                return catalog_record(sql('SELECT * FROM webos_wiki.open_project(%s,NULL)',(items[name],)).fetchone())
            return sql('SELECT * FROM webos_files.file_info(%s)',([name],)).fetchone()

        def catalog_record(row):
            return row[0],int(row[2].split('.')[1]),row[3],row[4]

        def token(rev):
            return f'{rev[0]}.{rev[1]}'

        def save(name,doc,prev=None):
            b=doc if isinstance(doc,bytes) else json.dumps(doc,ensure_ascii=False).encode()
            if catalog:
                item=prev[0] if prev else uuid4()
                row=sql('SELECT * FROM webos_wiki.save_project(%s,%s,%s,%s)',
                        (item,name,token(prev) if prev else None,b)).fetchone()
                items[name]=item
                return catalog_record(row)
            return sql("SELECT * FROM webos_files.accept_file(%s,%s,%s,%s,%s)",
                ([name],prev[2] if prev else None,b,sha256(b).hexdigest(),token(prev) if prev else None)).fetchone()

        def share(name,permission,rev,subject=None):
            recipient=subject or worker[0]
            if catalog:
                return one("SELECT webos_teams.share_app_document('workspace-wiki',%s,%s,%s,%s,%s)",
                           team,rev[0],token(rev),recipient,permission)
            return one("SELECT webos_teams.share_document('workspace-wiki',%s,%s,%s,%s,%s)",team,[name],token(rev),recipient,permission)

        def take(target,name,key):
            if catalog:
                item=one("SELECT webos_teams.take_app_document('workspace-wiki',%s,%s,%s,%s)",team,target,name,key)
                items[name]=item
                return item
            return one("SELECT webos_teams.take_document('workspace-wiki',%s,%s,%s,%s)",team,target,name,key)

        def submit(target,name,rev,base):
            if catalog:
                return one("SELECT webos_teams.submit_app_document('workspace-wiki',%s,%s,%s,%s,%s)",
                           team,target,rev[0],token(rev),token(base))
            return one("SELECT webos_teams.submit_document('workspace-wiki',%s,%s,%s,%s,%s)",team,target,[name],token(rev),token(base))

        def projects():
            if catalog:
                return sql("SELECT name,permission FROM webos_teams.document_sources('workspace-wiki') WHERE catalog").fetchall()
            return sql("SELECT name,permission FROM webos_teams.documents('workspace-wiki')").fetchall()

        def read(name,rev):
            if catalog:
                return json.loads(sql('SELECT * FROM webos_wiki.open_project(%s,%s)',(rev[0],token(rev))).fetchone()[5])
            return json.loads(one('SELECT webos_wiki.open_native(%s,%s,%s)',[name],*rev[:2]))

        manager,worker,other=account(),account(),account()
        team=uuid4()
        name='Receiving handbook.workspacewiki'
        local='Receiving working copy.workspacewiki'
        page=next(p['id'] for f in clean['files'] if f['path']=='tree.ywk' for p in f['pages'] if p['title']=='Dock checklist')
        def status(path,rev):
            if catalog:
                return one('SELECT webos_wiki.saved_procedure_status(%s,NULL,%s,%s)',team,rev[0],token(rev))
            return one('SELECT webos_wiki.procedure_status(%s,%s,%s)',team,[path],token(rev))
        def publish(rev,page_id=page):
            if catalog:
                return one('SELECT webos_wiki.publish_saved_procedure(%s,NULL,%s,%s,%s)',team,rev[0],token(rev),page_id)
            return one('SELECT webos_wiki.publish_procedure(%s,%s,%s,%s)',team,[name],token(rev),page_id)
        def acknowledge(path,rev,issue):
            if catalog:
                return one('SELECT webos_wiki.acknowledge_saved_procedure(%s,%s,NULL,%s,%s,%s)',team,target,rev[0],token(rev),issue)
            return one('SELECT webos_wiki.acknowledge_procedure(%s,%s,%s,%s,%s)',team,target,[path],token(rev),issue)

        with session(manager):
            one('SELECT webos_teams.create_business(%s,%s)',team,'Fictional receiving desk')
            home=save(name,clean)
            if catalog:
                assert [catalog_record(row) for row in sql('SELECT * FROM webos_wiki.list_projects(NULL)')]==[home]
                deny('Saving a different app document is refused','22023',lambda:save(name,{**clean,'app':'hiring'},home))
                deny('Procedure status requires a single selector','22023',lambda:one(
                    'SELECT webos_wiki.saved_procedure_status(%s,%s,%s,%s)',team,[name],home[0],token(home)))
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
            share(name,'read',home,colleague[0])
        with session(colleague):
            take(target,local,uuid4())
            colleague_file=info(local)
            colleague_at=acknowledge(local,colleague_file,issue)
        with session(other):
            assert projects()==[]
            deny('A different enrolled subject cannot take the handbook','42501',lambda:take(target,local,uuid4()))
        with session(worker):
            assert projects()==[(name,'read')]
            if catalog:
                deny('Team grant cannot open the manager’s private project ID directly','WF404',lambda:read(name,home))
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
            if catalog:
                deny('A stale manager save cannot replace the accepted edit','WF409',lambda:save(name,clean,home))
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
        if catalog:
            assert sql('''SELECT r.codec,r.opaque_digest IS NULL,
                    NOT EXISTS(SELECT FROM webos_files.location l WHERE (l.subject,l.id)=(p.subject,p.id)),
                    NOT EXISTS(SELECT FROM webos_files.content b WHERE b.digest=r.digest)
                FROM webos_files.app_project p JOIN webos_files.revision r USING(subject,id)
                WHERE (p.subject,p.id)=(%s,%s) ORDER BY r.ordinal''',(manager[0],home[0])).fetchall()==[
                    ('workspace-wiki/2-json-1',True,True,True)]*2
            results.append('The catalog stored two generated revisions and no serialized project blobs or named Files entries')
        if generated and not catalog:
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
        if retirement:
            def expire(credentials):
                subject=credentials[0]
                charge=str(uuid4())
                one('SELECT webos_credit.finish_signup(%s)',subject)
                one("SELECT webos_ledger.reserve_charge(%s,%s,9801,'Synthetic prior charge')",charge,subject)
                one("SELECT webos_ledger.finish_charge(%s,%s,'posted')",charge,subject)
                due=one('UPDATE webos_credit.account_lifetime SET paid_through='
                        'floor(extract(epoch FROM clock_timestamp()))-60 WHERE subject=%s RETURNING paid_through',subject)
                with db.transaction():
                    sql('SET LOCAL ROLE webos_live_renewal')
                    assert sql('SELECT rolsuper,rolbypassrls FROM pg_roles WHERE rolname=current_user').fetchone()==(False,False)
                    assert one('SELECT webos_credit.process_due(%s,%s)',subject,due)=='retiring'
                    assert one('SELECT webos_credit.process_due(%s,%s)',subject,due)=='skipped'
                    sql('RESET ROLE')

            def purge(credentials):
                with db.transaction():
                    sql('SET LOCAL ROLE webos_live_renewal')
                    result=one('SELECT webos_credit.purge_retired_files(%s)',credentials[0])
                    sql('RESET ROLE')
                    return result

            def with_private_asset(doc):
                private=deepcopy(doc)
                body=('Synthetic private attachment '+uuid4().hex).encode()
                digest=sha256(body).hexdigest()
                private['files'].append({'path':'assets/'+digest,'data':b64encode(body).decode()})
                private['files'].sort(key=lambda entry:entry['path'])
                return private,digest

            def published_bytes(publication,revision,acknowledged):
                assert sql("""
                    SELECT r.digest,encode(sha256(webos_files.revision_bytes(r.subject,r.id,r.ordinal)),'hex'),
                           a.acknowledged_at
                    FROM webos_wiki.publication p JOIN webos_wiki.snapshot s USING(snapshot)
                    JOIN webos_files.revision r ON (r.subject,r.id,r.ordinal)=(s.subject,s.item,s.ordinal)
                    JOIN webos_wiki.acknowledgement a ON a.publication=p.id
                    WHERE (p.id,r.subject,r.id,r.ordinal,a.worker)=(%s,%s,%s,%s,%s)
                    """,(publication,manager[0],*revision[:2],worker[0])).fetchall()==[
                    (revision[2],revision[2],acknowledged)
                ]

            idle=account()
            private_doc,private_asset=with_private_asset(rich)
            draft_doc,draft_asset=with_private_asset(clean)
            with session(manager):
                name='Retiring operations handbook.workspacewiki'
                open_draft=save(name,draft_doc)
                archived_book=save(name,clean,open_draft)
                archive_target=share(name,'read',archived_book)
                one('SELECT webos_teams.set_worker(%s,%s,true)',team,idle[0])
                assert share(name,'read',archived_book,idle[0])==archive_target
                publication=publish(archived_book)
                personal=save('Private notes.workspacewiki',private_doc)
                name='Closed handbook with signed receipt.workspacewiki'
                closed_draft=save(name,clean)
                closed=save(name,revised,closed_draft)
                closed_target=share(name,'read',closed)
                closed_issue=publish(closed)

            archived_copy='Working copy for retirement.workspacewiki'
            closed_copy='Previously issued procedure.workspacewiki'
            with session(worker):
                target=archive_target
                take(target,archived_copy,uuid4())
                signed_copy=info(archived_copy)
                acknowledgement=acknowledge(archived_copy,signed_copy,publication)
                target=closed_target
                take(target,closed_copy,uuid4())
                old_copy=info(closed_copy)
                closed_ack=acknowledge(closed_copy,old_copy,closed_issue)
            with session(idle):
                idle_copy=take(archive_target,'Unsubmitted working copy.workspacewiki',uuid4())

            with session(manager):
                deny('Files can neither invoke Wiki cleanup nor read its retirement view','42501',
                     lambda:one('SELECT webos_wiki.purge_private_project(%s,%s)',manager[0],personal[0]))
                deny('The Wiki edition receipt view stays private','42501',
                     lambda:sql('TABLE webos_wiki.receipt_editions'))
            deny('Renewal cannot delete the active manager’s Wiki or receipts','42501',lambda:purge(manager))
            expiry_table='app_project' if catalog else 'location'
            # Simulate a closed project with its original owner-facing listing removed.
            sql(f'DELETE FROM webos_files.{expiry_table} WHERE (subject,id)=(%s,%s)',(manager[0],closed[0]))
            if catalog:
                sql('DELETE FROM webos_teams.project WHERE (business,project)=(%s,%s)',(team,closed_target))
            assert not one('SELECT EXISTS(SELECT FROM webos_teams.project WHERE project=%s)',closed_target)
            assert not one('SELECT EXISTS(SELECT FROM webos_exchange.file_revision WHERE (owner_subject,item)=(%s,%s))',
                           manager[0],closed[0])
            expire(idle)
            assert purge(idle)==dict(removed=1,directories=1,content=0,preserved=0,deferred=0)
            assert not one('SELECT EXISTS(SELECT FROM webos_teams.working_copy WHERE (worker,item)=(%s,%s))',idle[0],idle_copy)
            assert one('SELECT EXISTS(SELECT FROM webos_teams.project WHERE project=%s)',archive_target)
            results.append('Retiring an unsubmitted worker copy leaves the active manager project intact')

            expire(manager)
            swept=purge(manager)
            assert swept['removed']==1 and swept['deferred']==0 and swept['content']==2,swept
            assert not one('SELECT EXISTS(SELECT FROM webos_files.content WHERE digest IN (%s,%s))',private_asset,draft_asset)
            assert not one('SELECT EXISTS(SELECT FROM webos_wiki.snapshot WHERE (subject,item)=(%s,%s))',
                           manager[0],personal[0])
            assert sql('SELECT ordinal FROM webos_files.revision WHERE (subject,id)=(%s,%s)',
                       (manager[0],archived_book[0])).fetchall()==[(2,)]
            assert sql('SELECT ordinal FROM webos_files.revision WHERE (subject,id)=(%s,%s)',
                       (manager[0],closed[0])).fetchall()==[(2,)]
            results.append('Private Wiki data and both unused attachments are gone and unissued drafts are pruned')
            retry=purge(manager)
            assert retry==dict(removed=0,directories=0,content=0,preserved=swept['preserved'],deferred=0),retry
            results.append('A repeated cleanup keeps all protected revisions and removes nothing twice')
            published_bytes(publication,archived_book,acknowledgement)
            published_bytes(closed_issue,closed,closed_ack)
            results.append('Both publication receipts still resolve their original checksums, including a publication with no team binding')
            with session(manager,ready=False):
                deny('The retired owner session cannot return to My files','42501',
                     lambda:one('SELECT webos_files.open_home()'))
            with session(worker):
                assert read(archived_copy,signed_copy)==clean and read(closed_copy,old_copy)==revised
                visible=status(archived_copy,signed_copy)['publications']
                assert len(visible)==1 and visible[0]['id']==str(publication) and visible[0]['digest']==archived_book[2]
                assert [receipt['worker'] for receipt in visible[0]['receipts']]==[worker[0]]
                reopened='Reopened archive after expiry.workspacewiki'
                take(archive_target,reopened,uuid4())
                assert info(reopened)[2]==archived_book[2]
                deny('Former project listing cannot reopen a retired Wiki it once shared','42501',
                     lambda:take(closed_target,'Closed project guess.workspacewiki',uuid4()))
            results.append('Active worker reopens the current archived handbook and exact acknowledgement through normal commands')
            with session(other):
                deny('Unrelated owner cannot use the archived Wiki project ID','42501',
                     lambda:take(archive_target,'Unrelated archive guess.workspacewiki',uuid4()))
            sql('SET CONSTRAINTS ALL IMMEDIATE')
        db.rollback()
    return results
