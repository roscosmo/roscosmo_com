// Serialized adapter, not a second executor. No qualification/private eval hooks.
let python, initializing = false, failed = false;
let queue = Promise.resolve();
const base = new URL('./', import.meta.url);
async function bytes(path) {
  const response = await fetch(new URL(path, base));
  if (!response.ok) throw Error(`Fetch ${path}: HTTP ${response.status}`);
  return new Uint8Array(await response.arrayBuffer());
}
async function verified(path, digest) {
  const value = await bytes(path);
  const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', value)), b => b.toString(16).padStart(2, '0')).join('');
  if (hash !== digest) throw Error(`Integrity failure: ${path}`);
  return value;
}
function invoke(name, value) {
  const fn = python.globals.get(name);
  try { return JSON.parse(fn(JSON.stringify(value))); }
  finally { fn.destroy(); }
}
async function execute(message) {
  if (message.kind === 'init') {
    if (python || initializing || failed) throw Error('Initialize once; replace the worker after failure');
    initializing = true;
    try {
      const manifest = JSON.parse(new TextDecoder().decode(await bytes('manifest.json')));
      const {loadPyodide} = await import(new URL('runtime/pyodide.mjs', base));
      python = await loadPyodide({indexURL: new URL('runtime/', base).href});
      await python.loadPackage(['pillow', 'jsonschema']);
      python.unpackArchive(await verified('backend.zip', manifest.files['backend.zip'].sha256), 'zip', {extractDir: '/backend'});
      await python.runPythonAsync("import sys\nsys.path.insert(0, '/backend/tools/authoring')");
      const bridge = new TextDecoder().decode(await verified('bridge.py', manifest.files['bridge.py'].sha256));
      await python.runPythonAsync(bridge);
      const hello = invoke('dispatch', {protocol_version:1,id:'runtime-init',operation:'service.hello',params:{}});
      if (!hello.ok || hello.result.service_api_version !== manifest.service_api_version || hello.protocol_version !== manifest.protocol_version)
        throw Error('Packaged service/API mismatch');
      const versions = JSON.parse(python.runPython("__import__('json').dumps({'python':__import__('sys').version.split()[0], 'packages':{n:__import__('importlib.metadata',fromlist=['version']).version(n) for n in ['Pillow','jsonschema','attrs','six','pyrsistent','referencing','rpds-py','typing-extensions','jsonschema-specifications']}})"));
      if (python.version !== manifest.pyodide || versions.python !== manifest.python) throw Error('Python/Pyodide version mismatch');
      for (const [name, version] of Object.entries(versions.packages)) {
        if (manifest.packages[name.toLowerCase().replaceAll('_','-')] !== version) throw Error('Dependency version mismatch: '+name);
      }
      return {manifest, hello:hello.result, versions, pyodide:python.version};
    } catch(error) { failed=true; throw error; }
    finally { initializing=false; }
  }
  if (!python || failed) throw Error('Initialize a healthy worker first');
  if (message.kind === 'rpc') return invoke('dispatch', message.request);
  if (message.kind === 'transport') return invoke('transport', message.request);
  throw Error('Unknown worker operation');
}
self.onmessage = ({data}) => {
  queue = queue.then(async () => {
    try { self.postMessage({id:data.id,result:await execute(data)}); }
    catch(error) { self.postMessage({id:data.id,error:{code:'BROWSER_TRANSPORT_ERROR',message:String(error)}}); }
  });
};
