/** Local storage adapters for the wiki and its test fixtures. */

/** In-memory backend for tests. */
export function memoryBackend() {
  const files = new Map();
  let clock = 1;
  return {
    kind: 'memory',
    files,
    writes: 0,
    fail: 0,
    async read(path) {
      if (this.fail > 0) {
        this.fail--;
        throw new Error('network');
      }
      const f = files.get(path);
      return f ? { bytes: f.bytes.slice(), modified: f.modified } : null;
    },
    async readBlob(path) {
      const f = files.get(path);
      return f ? new Blob([f.bytes]) : null;
    },
    async write(path, data) {
      if (this.fail > 0) {
        this.fail--;
        throw new Error('network');
      }
      const bytes = data instanceof Blob ? new Uint8Array(await data.arrayBuffer()) : new Uint8Array(data);
      const modified = Date.now() * 1000 + clock++;
      files.set(path, { bytes, modified });
      this.writes++;
      return { modified, size: bytes.length };
    },
    async stat(path) {
      const f = files.get(path);
      return f ? { modified: f.modified, size: f.bytes.length } : null;
    },
    async remove(path) {
      files.delete(path);
    },
    async list(dir) {
      const prefix = `${dir}/`;
      const names = new Map();
      for (const [path, f] of files) {
        if (!path.startsWith(prefix)) continue;
        const rest = path.slice(prefix.length);
        const name = rest.split('/')[0];
        names.set(name, { name, isDir: rest.includes('/'), modified: f.modified });
      }
      return [...names.values()];
    },
  };
}

/**
 * IndexedDB backend for the development sandbox (?local), so the app can
 * be tried without a Puter account. Development builds only.
 */
export async function indexedDbBackend(name = 'wiki-local') {
  const db = await new Promise((resolve, reject) => {
    const req = indexedDB.open(name, 1);
    req.onupgradeneeded = () => req.result.createObjectStore('files');
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
  const tx = (mode, fn) =>
    new Promise((resolve, reject) => {
      const t = db.transaction('files', mode);
      const store = t.objectStore('files');
      const req = fn(store);
      t.oncomplete = () => resolve(req?.result);
      t.onerror = () => reject(t.error);
    });
  return {
    kind: 'local',
    async read(path) {
      const f = await tx('readonly', (s) => s.get(path));
      return f ? { bytes: new Uint8Array(f.bytes), modified: f.modified } : null;
    },
    async readBlob(path) {
      const f = await tx('readonly', (s) => s.get(path));
      return f ? new Blob([f.bytes], { type: f.type || '' }) : null;
    },
    async write(path, data) {
      const bytes = data instanceof Blob ? new Uint8Array(await data.arrayBuffer()) : new Uint8Array(data);
      const modified = Date.now();
      await tx('readwrite', (s) => s.put({ bytes, modified, type: data.type || '' }, path));
      return { modified, size: bytes.length };
    },
    async stat(path) {
      const f = await tx('readonly', (s) => s.get(path));
      return f ? { modified: f.modified, size: f.bytes.length } : null;
    },
    async remove(path) {
      await tx('readwrite', (s) => s.delete(path));
    },
    async list(dir) {
      const keys = await tx('readonly', (s) => s.getAllKeys());
      const prefix = `${dir}/`;
      const names = new Map();
      for (const k of keys) {
        if (!String(k).startsWith(prefix)) continue;
        const rest = String(k).slice(prefix.length);
        names.set(rest.split('/')[0], { name: rest.split('/')[0], isDir: rest.includes('/'), modified: 0 });
      }
      return [...names.values()];
    },
  };
}

export function localKv(prefix = 'wiki-local:') {
  return {
    async get(key) {
      try {
        const v = localStorage.getItem(prefix + key);
        return v === null ? null : JSON.parse(v);
      } catch {
        return null;
      }
    },
    async set(key, value) {
      try {
        localStorage.setItem(prefix + key, JSON.stringify(value));
      } catch {
        /* storage full or blocked */
      }
      return true;
    },
  };
}

export function memoryKv() {
  const m = new Map();
  return {
    map: m,
    async get(key) {
      return m.has(key) ? structuredClone(m.get(key)) : null;
    },
    async set(key, value) {
      m.set(key, structuredClone(value));
      return true;
    },
  };
}
