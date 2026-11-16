# PeepOS API143 browser backend — transport version 1

This is a self-hosted browser runtime for public PeepOS authoring, preview and
admitted egg compilation. It is not Studio or a new game executor. No Python,
Electron, companion process or developer tools are required on end-user devices.
The worker has no private qualification, eval or finished-example operations.

## Hosting and initialization

Extract the complete distribution under one same-origin directory. Serve over
HTTPS (localhost HTTP is acceptable for development), not file://. Serve .js/.mjs
as JavaScript, .wasm as application/wasm and .json as application/json. Do not apply
SPA fallback HTML to missing runtime files. No cross-origin isolation, SharedArrayBuffer,
server RPC, COOP/COEP or threads are required. Allow worker-src 'self', connect-src
'self', and script-src 'self' 'wasm-unsafe-eval' under CSP; test stricter deployment
policies against your chosen browser. Python and all dependency wheels are local
runtime/ files. No CDN request is required by this distribution.

```javascript
const worker = new Worker(new URL('./peepos/worker.js', location.href), {type:'module'});
worker.postMessage({id:1, kind:'init'});
// response: {id:1,result:{manifest,hello,versions,pyodide}}
```

Use unique correlation IDs and a pending-request map. Worker replies are
{id,result} or {id,error:{code,message}}. Initialization is once per worker; replace
a worker after failed initialization. init checks actual service.hello API against the manifest and
protocol 1. Read returned versions rather than inferring Python from old lock-file
metadata. manifest.json identifies exact source, packaging provenance and hashes.
A qualification_candidate has uncommitted packaging and/or backend sources and is not a release build.
The --backend-worktree option is for precommit worker qualification only; it records
per-file source hashes and a base commit, with no claimed committed backend revision.

All operations are serialized inside the worker. Studio must also serialize its
revision-sensitive UI/preview operations and use returned revisions, never send
several commands with the same stale project_revision. Worker replacement loses
in-memory sessions. There is no filesystem persistence, autosave or service worker.
Installation-free does not imply offline across reloads: Studio owns caching,
IndexedDB/OPFS and recovery. Once all resources are served locally, no outside
network service is involved.

## Public service operations (kind: rpc)

```javascript
worker.postMessage({id:2,kind:'rpc',request:{
  protocol_version:1,id:'hello',operation:'service.hello',params:{}
}});
// result is the unchanged public envelope: {protocol_version,id,ok,result|error}
```

Transport errors and public service errors are separate. No PoC measurement wrapper
is present. Discover commands/schemas/capabilities from service.hello and the loaded
Scene. RPC has the existing 1 MiB JSON request limit. Keep API140 authoring/save,
preview, export readiness and hardware qualification separate. Do not rebuild an
egg for ordinary editing or rendering; honor preview_update/preview_snapshot and
revision invalidation fields. project.build_package remains an explicit operation.

## Browser files (kind: transport; not authoring commands)

Send {id,kind:'transport',request:{operation,...}}. These operations only manage the
worker's virtual filesystem; they do not edit the active document model.

- project.allocate -> {root}. Allocates a unique worker-local /work/*.peepproj path.
  Then public project.create({path:root,execution_semantics:'terminal_order_v1'}).
- project.import({data_base64}) -> {root}. ZIP must contain project.json at its
  root, not a wrapper directory. Then public project.load({path:root}).
- project.export({root}) -> {data_base64,mime_type}. First invoke public project.save
  with the current revision; export contains saved files, not unsaved session edits.
  Save the resulting ZIP to a browser download or Studio storage.
- file.write({root,path:'imports/unique-name.png',data_base64}) -> {path,bytes}.
  New imports/ paths only; overwrite and source-document editing are refused.
  Register/use that path through public asset/map/audio commands. Uploading bytes
  alone does not add an asset to the project. Choose a new path for replacements.
- file.read({root,path}) -> {path,data_base64}. Reads an existing project resource
  for Studio's asset display. It is not a route to backend or host files.

Archive/individual-file transfer is limited to 64 MiB; expanded archive <=64 MiB,
<=10,000 entries. Duplicate/case-colliding, traversal and nonregular entries fail.
Roots are worker-issued; never construct OS filesystem paths. No user project is
bundled. project.build_package returns package.blob_base64 and package.sha256;
create a Blob/download without modifying package bytes. Device limitations remain
as reported by build_issues, Scene export_ready and the build response.

## Preview, audio and ownership

Use public project.preview_reset, preview_input, preview_advance and preview_debug.
Supply project_revision and (after reset) preview_revision; debugging also uses
its debug_revision. Strict Run rejects incomplete executable work; editing/Save
remain possible. Ordinary terminal-order non-map editing/preview does not imply
non-map terminal-order device export.

Decode framebuffer.data_base64 as packed 1bpp: row_stride_bytes, MSB first; set bit
is black. Use width/height from the response. Draw only the returned committed
framebuffer (or preview_snapshot), not speculative debugger state.

Prepare audio with public project.audio_audition, which returns audio.wav_base64.
Decode/cache it with Web Audio; unlock/resume AudioContext from a user gesture.
Do not audition/recompile on every input. For scoped playback negotiate
scope_host:{version:1} on preview_reset (and audio preparation when required).
Process returned scope_input generation/snapshot_required and scope_audio records:

1. Send preview_input_snapshot with focus_generation and the actual held_sources
   when requested. Input press/release uses the current focus_generation; never
   replay held controls into a new recipient.
2. For scope_audio.pending_stop, stop actual matching Web Audio sources and await
   their ended callbacks. Only then call preview_audio_stop_complete with the
   matching audio_token and success:true. Report failure rather than fake success.
3. Complete a pending scope_menu transition through preview_menu_finish with its
   menu_token, current focus_generation and real held_sources.
4. Drain queued audio via preview_audio_take; play returned audio_commands using
   cue_id, volume/255 and audio_scope. Never play one response twice.
5. On blur/background or host interruption use preview_suspend, settle audio stops;
   preview_resume supplies current focus generation/held snapshot when required.
   Resuming a suspended menu returns to that menu, not implicitly to gameplay.

Advance preview from elapsed monotonic browser time with at most one request in
flight. Include elapsed work time; do not independently animate sprites in JS or
pack future LPBAM frames. Stop the ordinary tick/input pump while the debugger owns
execution; its explicit advance/step/continue commands control time and logic.
For complete endpoint details follow the pinned contract snapshot, especially
Input_Focus_API_Contract, Preview_Debugger_Foundation and Menu_Component_Contract.

## Dependency/provenance boundaries

Pyodide is pinned to 0.29.3. dependencies.lock.json gives every bundled dependency's
original URL, exact version, SHA-256 and size. Its Python wheels deliberately use
the Pyodide-compatible versions, not the desktop requirements.txt versions. The
worker reports actual CPython/package versions. Third-party wheel licenses are
retained inside their archives; runtime/LICENSE is Pyodide's upstream license.
SHA256SUMS.txt covers delivered files; the archive has an adjacent .zip.sha256.
Verify the release hash before deploying; hashes served beside a compromised
artifact are not independent authenticity proof.

This distribution introduces no new gameplay or firmware semantics. Desktop worker
acceptance results are supplied separately; no fresh Android, browser audio-device,
full combat hardware or Studio UX qualification is implied by packaging.
