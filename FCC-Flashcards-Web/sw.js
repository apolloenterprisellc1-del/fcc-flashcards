const CACHE='fcc-study-v2';
const FILES=['./','index.html','style.css?v=2','app.js?v=2','manifest.webmanifest','icon-192.png','icon-512.png','pools/el3.json','pools/el9.json','pools/el3.pdf','pools/el9.pdf'];
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(FILES.map(f=>new Request(f,{cache:'reload'})))).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const k of await caches.keys())if(k.startsWith('fcc-study-')&&k!==CACHE)await caches.delete(k);await self.clients.claim()})()));
self.addEventListener('fetch',e=>{
 if(e.request.method!=='GET'||new URL(e.request.url).origin!==self.location.origin)return;
 e.respondWith((async()=>{const c=await caches.open(CACHE),url=new URL(e.request.url);let cached=await c.match(e.request);
 // Refresh the HTML from the server when online so newly deployed versions are discoverable.
 if(e.request.mode==='navigate'&&!url.pathname.endsWith('.pdf')){try{const r=await fetch(e.request);if(r.ok){await c.put(e.request,r.clone());return r}}catch{}return cached||await c.match('./')||Response.error()}
 if(cached&&e.request.headers.has('range')&&url.pathname.endsWith('.pdf')){const bytes=await cached.arrayBuffer(),m=/^bytes=(\d*)-(\d*)$/.exec(e.request.headers.get('range'));if(m&&(m[1]||m[2])){const start=m[1]?+m[1]:Math.max(0,bytes.byteLength-Number(m[2])),end=m[1]&&m[2]?Math.min(+m[2],bytes.byteLength-1):bytes.byteLength-1;if(start<=end&&start<bytes.byteLength)return new Response(bytes.slice(start,end+1),{status:206,headers:{'Content-Type':'application/pdf','Content-Range':'bytes '+start+'-'+end+'/'+bytes.byteLength,'Content-Length':String(end-start+1),'Accept-Ranges':'bytes'}});return new Response(null,{status:416,headers:{'Content-Range':'bytes */'+bytes.byteLength}})}}
 if(cached)return cached;return fetch(e.request)
 })())
});
