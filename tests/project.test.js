import {describe,expect,it} from 'vitest';
import {Y,makeDoc} from '../src/data/ydoc.js';
import {addPage} from '../src/data/tree.js';
import {insertBlock,listBlocks} from '../src/data/page.js';
import {addThread,reply,editMessage,getThread} from '../src/data/comments.js';
import {initDatabase,listProps,addRow,addView,setValue,listRows} from '../src/data/database.js';
import {editorBytes,projectSnapshot} from '../webos/project.js';

const stored=doc=>({bytes:Y.encodeStateAsUpdate(doc)});
describe('editable native project facts',()=>{
  it('reopens the tree, both versions, table cell identifiers, replies, database and bytes',()=>{
    const tree=new Y.Doc(),page=new Y.Doc(),threadDoc=new Y.Doc(),db=new Y.Doc();
    const parent=addPage(tree,{title:'Handbook'}),child=addPage(tree,{title:'Receiving',parent});
    const data=addPage(tree,{kind:'database',title:'Deliveries'});
    const block=insertBlock(page,{delta:[{insert:'See '},{insert:'Handbook',attributes:{page:parent}},{insert:'\n'}]});
    const t=insertBlock(page,{type:'table',table:{header:true,rows:[['A','B'],['','C']]}});
    const checkpoint=stored(page);
    insertBlock(page,{text:'Count the jars.'});
    const thread=addThread(threadDoc,{block,text:'Count at the door.'});
    const message=reply(threadDoc,thread,'Done.');
    initDatabase(db);addView(db,{type:'board'});const row=addRow(db);
    addPage(tree,{id:row,parent:data,row:true,title:'Today'});
    const col=listProps(db).find(col=>col.type==='title');expect(col).toBeDefined();
    const raw=new Map([['tree.ywk',stored(tree)],['pages/'+child+'.ywk',stored(page)],['history/'+child+'/123.ywk',checkpoint],
      ['pages/'+child+'.c.ywk',stored(threadDoc)],['pages/'+data+'.ywk',stored(db)],['assets/example',{bytes:new Uint8Array([1,2,255])}]]);
    const before=projectSnapshot('example',raw,[{space:'personal',page:child}]);
    const rebuilt=new Map(before.files.map(file=>[file.path,{bytes:editorBytes(2,file)}]));
    expect(projectSnapshot('example',rebuilt,before.favorites)).toEqual(before);
    const pageCopy=makeDoc(rebuilt.get('pages/'+child+'.ywk').bytes);
    expect(listBlocks(pageCopy)).toEqual(listBlocks(page));
    expect(listBlocks(pageCopy).find(b=>b.id===t).table.rowIds).toHaveLength(2);
    const comments=makeDoc(rebuilt.get('pages/'+child+'.c.ywk').bytes);
    expect(editMessage(comments,thread,message,'Received and counted.')).toBe(true);
    expect(getThread(comments,thread).messages.at(-1).text).toBe('Received and counted.');
    const dbCopy=makeDoc(rebuilt.get('pages/'+data+'.ywk').bytes);
    expect(listRows(dbCopy).map(r=>r.id)).toEqual([row]);
    setValue(dbCopy,row,'note','edited');expect(listRows(dbCopy)[0].values.note).toBe('edited');
  });
  it('rejects duplicate identifiers and input that would silently lose data',()=>{
    const entry={id:'a',kind:'page',title:'A',parent:null};
    expect(()=>editorBytes(2,{path:'tree.ywk',pages:[entry,entry]})).toThrow();
    expect(()=>editorBytes(2,{path:'tree.ywk',pages:[{...entry,undeclared:true}]})).toThrow();
    expect(()=>editorBytes(2,{path:'pages/a.ywk',blocks:[{id:'b',order:'k',type:'paragraph',indent:0,delta:[{retain:2}]}]})).toThrow();
  });
});

it('includes deferred edit metadata in the save even when a cell write schedules it',async()=>{
  const {deferEdit,hasPendingEdits,flushPendingEdits}=await import('../src/lib/dom.js');
  const saved=[];
  const stamp=deferEdit(()=>saved.push('timestamp'),4000);
  const cell=deferEdit(()=>{saved.push('cell');stamp();},400);
  cell();expect(hasPendingEdits()).toBe(true);
  flushPendingEdits();expect(saved).toEqual(['cell','timestamp']);expect(hasPendingEdits()).toBe(false);
  stamp.flush();expect(saved).toEqual(['cell','timestamp']);
});
