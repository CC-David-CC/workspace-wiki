import { h } from '../lib/dom.js';
import { allPages, ancestors, displayTitle } from '../data/tree.js';
import { openDialog } from './dialog.js';

export async function openPageLinks(app, space, pageId) {
  const content = h('div', h('p', { role: 'status' }, 'Checking links in this workspace…'));
  let closed = false;
  const dialog = openDialog({ title: 'Linked pages', body: content, wide: true, onClose: () => { closed = true; } });

  try {
    const pages = new Map(allPages(space.tree).map((page) => [page.id, page]));
    const paths = new Map();
    const pathTo = (id) => {
      if (!paths.has(id)) paths.set(id, ancestors(space.tree, id));
      return paths.get(id);
    };
    const trashed = (id) => pathTo(id).some((entry) => entry.trashed);
    const outgoing = [...await space.pageReferences(pageId)];
    const incoming = [];
    let scanned = 0;
    for (const page of pages.values()) {
      if (closed) return;
      if (page.id === pageId || trashed(page.id)) continue;
      if ((await space.pageReferences(page.id)).has(pageId)) incoming.push(page.id);
      if (++scanned % 50 === 0) await new Promise((resolve) => setTimeout(resolve, 0));
    }
    if (closed) return;

    const section = (heading, ids, empty) => h('section',
      h('h3', `${heading} (${ids.length})`),
      ids.length
        ? h('ul', ids.map((id) => {
          const target = pages.get(id);
          if (!target) return h('li', 'Missing page');
          const path = pathTo(id).map(displayTitle).join(' / ');
          if (trashed(id)) return h('li', path + ' · In trash');
          return h('li', h('button.btn', { type: 'button', onclick: () => {
            dialog.close();
            app.open(space, id);
          } }, path));
        }))
        : h('p', empty));

    content.replaceChildren(
      section('Links to this page', incoming, 'No other pages link here.'),
      section('Links from this page', outgoing, 'This page has no page links.'));
  } catch (error) {
    if (!closed) content.replaceChildren(h('p', { role: 'alert' }, error.message || 'Links could not be checked.'));
  }
}
