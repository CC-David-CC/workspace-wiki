function node(tag,text) {
  const element=document.createElement(tag);
  if(text!==undefined) element.textContent=text;
  return element;
}
function button(label) {
  const element=node('button',label);
  element.type='button';
  return element;
}
function field(label,control) {
  const element=node('label',label+' ');
  element.append(control);
  return element;
}
function option(value,label) {
  const element=node('option',label);
  element.value=value;
  return element;
}

export function installProcedures(studio,context,signal) {
  const launch=button('Procedures');
  studio.element.querySelector('.binary-studio-tools').append(launch);
  launch.addEventListener('click',open,{signal});

  function open() {
    if(studio.element.querySelector('.wiki-procedures')) return;
    const dialog=node('dialog'),body=node('section'),message=node('p');
    const business=node('select'),close=button('Close');
    let binding;
    dialog.className='wiki-procedures';
    dialog.setAttribute('aria-label','Procedures');
    dialog.style.cssText='width:min(38rem,90vw);max-height:85dvh;overflow:auto;overflow-wrap:anywhere';
    message.setAttribute('role','status');
    dialog.append(node('h2','Procedures'),field('Business',business),body,message,close);
    studio.element.append(dialog);dialog.showModal();
    const end=()=>dialog.close();
    close.onclick=end;
    signal.addEventListener('abort',end,{once:true});
    dialog.addEventListener('close',()=>{
      signal.removeEventListener('abort',end);dialog.remove();launch.focus();
    },{once:true});

    function active() {
      if(!dialog.open || !context.valid() || signal.aborted) throw new DOMException('Session ended','AbortError');
    }
    async function request(operation,fields={}) {
      active();
      const result=await context.files.request(operation,{resource:'workspace-wiki',...fields});
      active();return result;
    }
    function saved() {
      const current=studio.inspect();
      if((!current.project && !current.path) || current.dirty || !current.acceptedRevision) throw Error('Open a saved handbook before reviewing procedures.');
      if(current.project) return {item:current.project,revision:current.acceptedRevision};
      return {path:current.path,revision:current.acceptedRevision};
    }
    function params() {
      const current=saved();
      if(current.item!==binding.item || current.path!==binding.path || current.revision!==binding.revision) {
        throw Error('Reopen Procedures to review the current handbook.');
      }
      return {business:business.value,...binding};
    }
    let busy=false;
    async function run(work) {
      if(busy) return;
      busy=true;body.inert=true;business.disabled=true;message.textContent='';
      try {await work();}
      catch(error) {
        if(dialog.open && error.name!=='AbortError') message.textContent=error.status===409
          ? 'The revision changed. Open a current saved copy and review it again.'
          : error.status===403?'Access refused for this account and handbook.':error.message;
      } finally {busy=false;body.inert=false;business.disabled=false;}
    }
    function publication(issue,state) {
      const section=node('section');
      section.append(node('h3',issue.title),node('p',(issue.current?'Current':'Previous')+' revision '+issue.revision),
        node('p','SHA-256 '+issue.digest));
      for(const receipt of issue.receipts) section.append(node('p','Acknowledged by '+receipt.worker+' at '+receipt.at));
      if(state.role==='worker' && issue.current && !issue.receipts.length) {
        const confirm=node('input'),submit=button('Acknowledge revision');
        confirm.type='checkbox';submit.disabled=true;
        confirm.onchange=()=>{submit.disabled=!confirm.checked;};
        submit.onclick=()=>run(async()=>{
          if(!confirm.checked) return;
          const result=await request('procedure-acknowledge',{...params(),project:state.project,publication:issue.id,confirmed:true});
          await show();message.textContent='Acknowledgement recorded at '+result.acknowledgedAt+'.';
        });
        section.append(field('I have read this page at the revision shown',confirm),submit);
      }
      return section;
    }
    async function show() {
      body.replaceChildren();
      const state=await request('procedure-status',params());
      if(state.outdated) {
        body.append(node('p','Take a current working copy through Team projects and open it to acknowledge this handbook.'));
        return;
      }
      if(!state.shared) {
        body.append(node('p','Share this saved handbook through Team projects before publishing a page.'));
        return;
      }
      if(state.role==='manager' && state.pages.length) {
        const page=node('select'),publish=button('Publish page revision');
        for(const p of state.pages) page.append(option(p.page,p.title));
        publish.onclick=()=>run(async()=>{
          await request('procedure-publish',{...params(),page:page.value});
          await show();message.textContent='Published this page revision.';
        });
        body.append(field('Page',page),publish);
      }
      if(!state.publications.length) body.append(node('p','No published procedures in this revision.'));
      for(const issue of state.publications) body.append(publication(issue,state));
    }
    business.onchange=()=>run(show);
    void run(async()=>{
      binding=saved();
      const {businesses}=await request('team-list');
      const {copy}=binding.item ? await request('team-app-copy',{item:binding.item})
        : await request('team-copy',{path:binding.path});
      const choices=businesses.filter(b=>copy?b.id===copy.business:b.role==='manager');
      for(const b of choices) business.append(option(b.id,b.name));
      if(choices.length) await show();
      else message.textContent='Open an assigned handbook working copy or a handbook your business manages.';
    });
  }
}
