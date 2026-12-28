import {publicForSource,sourceForPublic} from '../../../tools/site/source-layout.mjs';
/** Product integration: real tables, original downloads, and browser-local part state. */
import assert from 'node:assert/strict';
import {mkdir,readFile,writeFile} from 'node:fs/promises';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {validatePreparedProject} from '../../../software/site/designer/assembly/print-selection.js';
import {validateGuide} from '../../../software/site/designer/kit/assembly/guide.js';
import {parseHTML} from 'linkedom';
import {chromium,webkit} from '@playwright/test';
const base=(process.env.SITE_URL||'http://127.0.0.1:8893').replace(/\/$/,'');
const engine=process.env.PLAYWRIGHT_BROWSER==='webkit'?webkit:chromium;
const out=process.env.TEST_OUTPUT||'/tmp/gyropup-build-portal';await mkdir(out,{recursive:true});
const browser=await engine.launch(engine===chromium?{channel:process.env.PLAYWRIGHT_CHANNEL==='chromium'?undefined:'chrome',headless:true,args:['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']}:{headless:true});
const context=await browser.newContext({viewport:{width:1280,height:900}});await context.addInitScript(()=>sessionStorage.setItem('gyropup.prototype-notice','2026-10-29-v1'));
const page=await context.newPage(),errors=[];page.setDefaultTimeout(60000);page.on('pageerror',error=>errors.push(error.message));
const navigation={};page.on('request',request=>{if(request.isNavigationRequest()&&request.frame()===page.mainFrame())Object.assign(navigation,{requested:new URL(request.url()).pathname,requestedAt:new Date().toISOString(),committed:null,domContentLoadedAt:null,loadedAt:null});});page.on('framenavigated',frame=>{if(frame===page.mainFrame())navigation.committed=new URL(frame.url()).pathname;});page.on('domcontentloaded',()=>navigation.domContentLoadedAt=new Date().toISOString());page.on('load',()=>navigation.loadedAt=new Date().toISOString());
const phases=[],pagination=[],photoFailure={intercepted:0,failures:[]};const phase=name=>{phases.push({name,at:new Date().toISOString()});console.log('PHASE',name);};
// page.evaluate does not inherit Playwright's default action timeout: bound observers in Node too.
const evaluate=page.evaluate.bind(page);page.evaluate=async(...args)=>{let timer;try{return await Promise.race([evaluate(...args),new Promise((_,reject)=>timer=setTimeout(()=>reject(new Error('Page observer exceeded existing60s budget during '+phases.at(-1)?.name)),60000))]);}finally{clearTimeout(timer);}};
const ready=async()=>{await page.waitForFunction(()=>document.body.dataset.ready==='1');const details=page.locator('#build-details');if(await details.count())await details.evaluate(el=>el.open=true);};
const checkModelActions=async()=>{
 await page.locator('[data-model-preview]').first().waitFor({state:'attached'});
 await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
 const rows=await page.locator('tr').evaluateAll(rows=>rows.map(row=>{
  const originals=[...row.querySelectorAll('a[data-model-original]')],previews=[...row.querySelectorAll('a[data-model-preview]')];
  return {key:row.dataset.partKey||row.textContent.trim().slice(0,40),
   files:[...new Set(originals.map(a=>new URL(a.href,location.href).pathname))].sort(),
   previews:previews.map(a=>new URL(a.href,location.href).searchParams.get('file')).sort(),
   downloads:originals.every(a=>a.hasAttribute('download')),
   identityVisible:!row.querySelector('.cad-part-identity')||previews.every(a=>a.parentElement===row.querySelector('.cad-part-identity'))};
 }).filter(row=>row.files.length));
 assert.ok(rows.length>0,'Real BOM contains downloadable models');
 for(const row of rows){assert.deepEqual(row.previews,row.files,row.key+' has exactly one preview per model');assert.equal(row.downloads,true,row.key);assert.equal(row.identityVisible,true,row.key+' keeps preview with part identity');}
};
const view=async id=>{const button=page.locator(`[data-build-tab=${id}]`);if(await button.count())await button.click();};
const exported=async()=>{await view('setup');const download=page.waitForEvent('download');await page.getByRole('button',{name:'Export progress',exact:true}).click();return JSON.parse(await readFile(await(await download).path(),'utf8'));};
const checkNativeSort=async(table,column,direction)=>{
 const before=await table.locator('tbody tr:not([data-fixed])').evaluateAll(rows=>rows.map(row=>row.dataset.partKey||row.textContent));
 const header=table.locator('thead th').nth(column),button=header.locator('button');
 await button.click();if(direction==='descending')await button.click();
 assert.equal(await header.getAttribute('aria-sort'),direction);
 const values=await table.locator('tbody tr:not([data-fixed])').evaluateAll((rows,index)=>rows.map(row=>row.cells[index].dataset.sortValue??''),column);
 const known=values.filter(value=>value!=='').map(Number);assert.ok(known.length>1);
 assert.deepEqual(known,[...known].sort((a,b)=>direction==='ascending'?a-b:b-a));
 const firstUnknown=values.indexOf('');if(firstUnknown>=0)assert.ok(values.slice(firstUnknown).every(value=>value===''));
 const after=await table.locator('tbody tr:not([data-fixed])').evaluateAll(rows=>rows.map(row=>row.dataset.partKey||row.textContent));assert.deepEqual([...before].sort(),[...after].sort());
};
try{
 const version=await(await context.request.get(base+'/version.json')).json();
 const wasm=await context.request.get(base+'/designer/kit/vendor/occt-import-js/occt-import-js.wasm',{method:'HEAD'});assert.equal(wasm.status(),200);assert.match(wasm.headers()['content-type'],/^application\/wasm/);
 phase('initial Progress model actions');await page.goto(base+'/designer/progress.html');await ready();await checkModelActions();
 const progressKeys=await page.locator('tr[data-part-key^="buy/"]').evaluateAll(rows=>rows.map(row=>row.dataset.partKey));
 assert.ok(progressKeys.length>20);assert.equal(await page.locator('table:not(.cad-part-table)').count(),0);
 phase('initial Build model actions');await page.goto(base+'/designer/build.html');await ready();await checkModelActions();
 assert.match(await page.locator('[data-current-source-note]').innerText(),/original BotWheel leg prototype/);
 assert.match(await page.locator('[data-current-source-note]').innerText(),/current-body order\/print plan and D69 procurement remain pending/);
 assert.match(await page.locator('#streams .stream').filter({has:page.locator('[data-stream="leg"]')}).innerText(),/Original printed-leg files remain available/);
 assert.match(await page.locator('#streams .stream').filter({has:page.locator('[data-stream="body"]')}).innerText(),/do not establish the current front\/rear holder/);
 assert.equal(await page.locator('table:not(.cad-part-table)').count(),0);
 assert.equal(await page.getByRole('button',{name:/^Picture: sort/}).count(),0,'Picture-only columns have no meaningless sort control');
 phase('workstream totals and source qualifications');const summaries=await page.evaluate(()=>({total:+document.querySelector('#sum-total').dataset.usd,sellers:[...document.querySelectorAll('#sellertable tbody tr[data-seller]')].reduce((sum,row)=>sum+ +row.dataset.usd,0),made:+document.querySelector('#sum-made').dataset.usd,hours:+document.querySelector('#sum-hours').dataset.h}));
 assert.ok(Math.abs(summaries.total-summaries.sellers)<.01);assert.ok(summaries.made>0&&summaries.hours>0);
 // Archived print metadata stays visible beside its queue and mixed totals,
 // then leaves those totals when that workstream is excluded. Other streams
 // must not inherit the turret's historical status.
 assert.equal(await page.locator('#queue .print-history-note').count(),1);
 assert.match(await page.locator('#queue .print-history-note').textContent(),/lack current source receipts/);
 assert.equal(await page.locator('#streams .print-history-note').count(),1);
 assert.equal(await page.locator('#streams .print-history-note').evaluate(note=>note.closest('.stream').querySelector('input[data-stream]').dataset.stream),'turret');
 assert.equal(await page.locator('#summary .print-history-total').count(),1);
 assert.equal(await page.locator('#printlede .print-history-total').count(),1);
 assert.equal(await page.locator('#orders .print-history-total').count(),1);
 assert.equal(await page.locator('#queue .print-history-note a').count(),2);
 const turretToggle=page.locator('#streams input[data-stream="turret"]');
 await view('setup');await turretToggle.uncheck();
 assert.equal(await page.locator('#queue .print-history-note').count(),0);
 assert.equal(await page.locator('#summary .print-history-total, #printlede .print-history-total, #orders .print-history-total').count(),0);
 assert.equal(await page.locator('#queue tr[data-part-key^="print/turret/"]').count(),0);
 assert.ok(await page.locator('#queue tr[data-part-key^="print/body/"]').count()>0);
 assert.ok(Number(await page.locator('#sum-hours').getAttribute('data-h'))<summaries.hours);
 await turretToggle.check();await checkModelActions();
 assert.equal(await page.locator('#queue .print-history-note').count(),1);
 assert.equal(Number(await page.locator('#sum-hours').getAttribute('data-h')),summaries.hours);
 const shared=await page.locator('#orders tr[data-part-key]').evaluateAll((rows,keys)=>rows.find(row=>keys.includes(row.dataset.partKey)&&row.closest('table').tBodies[0].rows.length>2)?.dataset.partKey,progressKeys);assert.ok(shared,'Build and Progress share catalog part identities');

 phase('orders native sorting');const target=page.locator('#orders tr[data-part-key='+JSON.stringify(shared)+']');
 await view('buy');const table=page.locator('#orders table');await checkNativeSort(table,4,'ascending');
 phase('orders search and checkbox selection');const label=await target.getAttribute('data-part-label');
 const search=page.locator('#orders').getByRole('searchbox');await search.fill(label);await target.locator('input[type=checkbox]').first().check();assert.equal(await target.isVisible(),true);assert.equal(await target.locator('input').first().isChecked(),true);await search.fill('');
 // Every source order row is reachable through actual pagination, with no infinite visible list.
 phase('every native orders pagination page');const reached=new Set(),pageSize=Number(await table.getAttribute('data-page-size')),rowCount=await table.locator('tbody tr[data-part-key]').count();assert.ok(Number.isInteger(pageSize)&&pageSize>0);const expectedPages=Math.max(1,Math.ceil(rowCount/pageSize));let pages=0;const next=page.getByRole('button',{name:'Next page of All orders',exact:true});
 for(;pages<expectedPages;pages++){
  const expected=`Page ${pages+1} of ${expectedPages}`;await page.waitForFunction(expected=>document.querySelector('nav[aria-label="All orders pages"] span')?.textContent===expected,expected);
  const keys=await table.locator('tbody tr:visible').evaluateAll(rows=>rows.map(row=>row.dataset.partKey));for(const key of keys)reached.add(key);pagination.push({page:pages+1,expectedPages,visible:keys.length,at:new Date().toISOString()});console.log('PAGE',expected,keys.length,'visible rows');
  assert.equal(await next.isDisabled(),pages===expectedPages-1,'Only the exact final native page disables Next');if(pages<expectedPages-1)await next.click();
 }
 assert.equal(reached.size,rowCount);assert.equal(pages,expectedPages);assert.ok(pages>1);
 phase('workstream rerender and persistent import/export');await view('setup');const body=page.locator('[data-stream=body]');await body.uncheck();await body.check();await checkModelActions();await view('buy');await search.fill(label);assert.equal(await target.locator('input').first().isChecked(),true);
 assert.equal(await page.locator('#orders .cad-table-tools').count(),await page.locator('#orders table').count(),'Rerender disposes old toolbars');
 await page.reload();await ready();await view('buy');await search.fill(label);assert.equal(await target.locator('input').first().isChecked(),true);
 const saved=await exported();assert.equal(saved.project,'gyropup');assert.equal(saved.parts[shared].ordered,true);
 const input=page.locator('.cad-progress-tools input[type=file]');
 await input.setInputFiles({name:'invalid.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({version:1,project:'gyropup',parts:{[shared]:{ordered:false},broken:{ordered:'yes'}}}))});
 await page.waitForFunction(()=>document.querySelector('.cad-progress-receipt').textContent.includes('unsupported status'));assert.deepEqual(await exported(),saved,'Invalid imports are atomic');
 await input.setInputFiles({name:'valid.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify({version:1,project:'gyropup',parts:{[shared]:{inHand:true}}}))});
 await page.waitForFunction(()=>document.querySelector('.cad-progress-receipt').textContent.includes('Imported'));assert.equal(await target.locator('input').nth(1).isChecked(),true);
 phase('shared Progress checklists');await page.goto(base+'/designer/progress.html');await ready();const other=page.locator('tr[data-part-key='+JSON.stringify(shared)+']').first();assert.equal(await other.locator('input').first().isChecked(),true);assert.equal(await other.locator('input').nth(1).isChecked(),true);
 await page.getByRole('link',{name:'Parts & prints',exact:true}).click();
 assert.equal(await page.locator('#parts').evaluate(el=>el.open),true,'The ordinary section jump reveals the native disclosure');
 await page.getByText('Leg · what to buy',{exact:true}).click();
 const parts=page.locator('#buy table').first();await parts.locator('thead th').nth(1).locator('button').click();
 const names=await parts.locator('tbody tr').evaluateAll(rows=>rows.map(row=>row.cells[1].textContent.trim()));assert.deepEqual(names,[...names].sort(new Intl.Collator(undefined,{numeric:true,sensitivity:'base'}).compare));
 await page.getByText('Leg · what to print',{exact:true}).click();
 const prints=page.locator('#print table');await checkNativeSort(prints,7,'ascending');await prints.locator('tbody input[type=checkbox]').first().check();
 const printedKey=await prints.locator('tbody tr').first().getAttribute('data-part-key');await page.reload();await ready();assert.equal(await page.locator('tr[data-part-key='+JSON.stringify(printedKey)+'] input').first().isChecked(),true);
 phase('exact guide dependencies and prepared project inventory');const inventory=await(await context.request.get(base+'/site/models.json')).json();
 // Check every original against the served revision's Git tree, not a frozen
 // file count or the inventory endpoint's own claim of completeness.
 assert.match(version.revision,/^[a-f0-9]{40}$/);
 const publishedRoots=['hardware','software','docs'];
 const committed=execFileSync('git',['ls-tree','-rz','--name-only',version.revision,'--',...publishedRoots],{cwd:new URL('../../../', import.meta.url)}).toString().split('\0').filter(Boolean);
 // Only verified manifest members qualify for the presentation inventory.
 const gitBytes=published=>execFileSync('git',['show',version.revision+':'+sourceForPublic(published)],{cwd:new URL('../../../',import.meta.url),maxBuffer:16<<20});
 const digest=bytes=>createHash('sha256').update(bytes).digest('hex'),presentationModels=new Set();
 const guideIndex=JSON.parse(gitBytes('/web/build-guides/index.json'));
 const boundGuides=[],owners=new Map();
 for(const row of guideIndex.snapshots){
  const guideURL=new URL(row.file,base+'/web/build-guides/index.json'),guideRaw=gitBytes(guideURL.pathname);assert.equal(digest(guideRaw),row.sha256);
  const guide=JSON.parse(guideRaw),modelURL=new URL(guide.model.file,guideURL),modelRaw=gitBytes(modelURL.pathname);assert.equal(digest(modelRaw),guide.model.sha256);
  const model=JSON.parse(modelRaw);validateGuide(guide,model);const folder=new URL('.',guideURL).pathname+'meshes/';assert.ok(folder.startsWith('/web/build-guides/'));
  boundGuides.push({row,guideURL,modelURL,guide,model,folder});
  for(const part of model.parts){const file=new URL(part.file,modelURL).pathname;if(file.startsWith(folder)){assert.ok(file.endsWith('.stl'));if(owners.has(file))assert.equal(owners.get(file),part.sha256);owners.set(file,part.sha256);}}
 }
 for(const {row,modelURL,model}of boundGuides)for(const part of model.parts){
  const file=new URL(part.file,modelURL).pathname;
  assert.equal(owners.get(file),part.sha256,'Every shared neutral dependency has an exact indexed owner: '+row.id+' '+file);
  assert.equal(digest(gitBytes(file)),part.sha256,'Guide derivative matches the immutable served revision');
  const response=await context.request.get(base+file);assert.equal(response.status(),200);assert.equal(digest(await response.body()),part.sha256,'Guide derivatives remain available at their exact public URL');presentationModels.add(file);
 }
 assert.ok(presentationModels.size>0);
 const guidePresentationCount=presentationModels.size;
 phase('exact adopted current presentation cache');
 const authorityPath='/designer/robot_current_source.js';
 const authorityBytes=gitBytes(authorityPath);
 const authorityResponse=await context.request.get(base+authorityPath);
 assert.equal(authorityResponse.status(),200);
 assert.equal(digest(await authorityResponse.body()),digest(authorityBytes));
 const literal=authorityBytes.toString('utf8').match(/^export const CURRENT_ROBOT_SOURCE = (\{.*\});$/m);
 assert.ok(literal,'Current presentation uses the adopted source descriptor');
 const authority=JSON.parse(literal[1]);
 assert.deepEqual(authority,{file:'web/robot-current/manifest.json',sha256:'3183870617a7ca3182c4a79a2afd8890a546ac2a3353cacc98e5295a63e64fe3'});
 async function currentBytes(file,wanted){
  const bytes=gitBytes(file);
  assert.equal(digest(bytes),wanted,file+' matches the immutable served revision');
  const response=await context.request.get(base+file);
  assert.equal(response.status(),200,file);
  const served=await response.body();
  await response.dispose();
  assert.equal(digest(served),wanted,file+' matches its public bytes');
  return bytes;
 }
 const currentManifest=JSON.parse(await currentBytes('/'+authority.file,authority.sha256));
 assert.equal(currentManifest.collection_sha256,'7c2f1905474a8c89bdc477ea472f5c826e57c674aa222f2134f6a0a4138d5a67');
 const currentCollection=JSON.parse(await currentBytes('/web/robot-current/collection.json',currentManifest.collection_sha256));
 assert.equal(currentCollection.source_commit,'3a40891962b0b0a04625e070700f1d130bea3c7b');
 assert.equal(currentManifest.native_source,currentCollection.source_commit);
 const collectedParts=new Map(currentCollection.parts.map(part=>[part.name,part]));
 assert.equal(currentCollection.parts.length,224);
 assert.equal(collectedParts.size,224);
 assert.equal(currentManifest.parts.length,224);
 const currentNames=new Set(),currentFiles=new Set();
 for(const part of currentManifest.parts){
  assert.ok(!currentNames.has(part.name),'Unique current instance: '+part.name);
  currentNames.add(part.name);
  const collected=collectedParts.get(part.name);
  assert.ok(collected,'Current instance belongs to the native collection: '+part.name);
  assert.equal(part.file,collected.file,part.name);
  assert.equal(part.sha256,collected.sha256,part.name);
  assert.match(part.file,/^meshes\/[A-Za-z0-9_-]+\.stl$/);
  const file='/web/robot-current/'+part.file;
  assert.ok(!currentFiles.has(file),'Unique current mesh file: '+file);
  currentFiles.add(file);
  await currentBytes(file,part.sha256);
  presentationModels.add(file);
 }
 assert.equal(currentFiles.size,224);
 const preparedModels=new Set();
 for(const {guide}of boundGuides)for(const mapping of Object.values(guide.source?.manufacturing_by_part||{}))for(const project of mapping.prepared_projects||[]){
  validatePreparedProject(mapping,project);
  for(const original of mapping.originals)assert.equal(digest(gitBytes(original.public_file)),original.sha256,'Prepared project retains its exact manufacturing original');
  assert.equal(digest(gitBytes(project.public_file)),project.sha256,'Prepared derivative matches the immutable served revision');
  const response=await context.request.get(base+project.public_file);assert.equal(response.status(),200);assert.equal(digest(await response.body()),project.sha256);preparedModels.add(project.public_file);
 }
 assert.equal(preparedModels.size,1,'Only the reviewed content-addressed hip project is separate from engineering originals');
 phase('all original inventory and adjacent download links');const expectedModels=committed.filter(file=>/\.(stl|step|stp|3mf)$/i.test(file)).map(publicForSource).filter(Boolean).map(file=>'/'+file).filter(file=>!presentationModels.has(file)&&!preparedModels.has(file)).sort();
 assert.ok(expectedModels.length>0,'Served revision contains original CAD files');
 const retiredTree=execFileSync('git',['rev-parse',version.revision+':hardware/exports/links'],{cwd:new URL('../../../',import.meta.url),encoding:'utf8'}).trim();
 // Only the frozen serial-link tree can be accounted for as archived.
 // Derive its paths from Git independently of the site publication filter.
 assert.equal(retiredTree,'8e3d26f19d8a1b7a471ee78764ca134362aef5cb','Retired links and their manifest are unchanged');
 const archived=committed.filter(file=>file.startsWith('hardware/exports/links/')&&file.endsWith('.stl')).map(file=>'/'+publicForSource(file));
 assert.equal(archived.length,39);
 for(const file of [...archived,'/exports/links/manifest.json']){
  const response=await context.request.get(base+file);
  try{assert.equal(response.status(),404,file+' is archived and must stay out of downloads');}
  finally{await response.dispose();}
 }
 const published=inventory.files.map(file=>file.path);
 assert.deepEqual([...published,...archived].sort(),expectedModels,'Every committed engineering original appears exactly once in downloads or the frozen archive');
 for(const file of inventory.files)assert.equal(file.format,file.path.split('.').pop().toLowerCase());
 // Every published original has its own adjacent directory preview and unchanged download.
 const directories=new Map();for(const file of inventory.files){const dir=file.path.slice(0,file.path.lastIndexOf('/')+1);if(!directories.has(dir))directories.set(dir,[]);directories.get(dir).push(file);}
 for(const [dir,files] of directories){const response=await context.request.get(base+dir);assert.equal(response.status(),200);const {document}=parseHTML(await response.text());for(const file of files){const name=file.path.split('/').pop(),original=[...document.querySelectorAll('a[data-model-original]')].find(a=>decodeURIComponent(new URL(a.getAttribute('href'),base+dir).pathname)===file.path);assert.ok(original,file.path+' original');const preview=original.nextElementSibling;assert.ok(preview.hasAttribute('data-model-preview'),file.path+' preview');assert.equal(new URL(preview.getAttribute('href'),base).searchParams.get('file'),file.path);assert.ok(original.hasAttribute('download'));}}
 phase('procurement media and phone layouts');
 const media=await(await context.request.get(base+'/catalog/images.json')).json();
 // Arm the failure before navigation: lazy images may already be loaded by
 // the time the table is ready, and a later route cannot undo a completed fetch.
 page.on('requestfailed',request=>{if(request.url()===media.petg.image_url)photoFailure.failures.push(request.failure()?.errorText||'unknown');});
 await page.route(url=>url.href===media.petg.image_url,async route=>{photoFailure.intercepted++;await route.abort('failed');});
 await page.goto(base+'/designer/build.html');await ready();
 const shown=await page.locator('#made tr[data-part-key],#queue tr[data-part-key^="print/body/"]').evaluateAll(rows=>rows.map(row=>({key:row.dataset.partKey.replace(/^(made|print)\//,''),src:row.querySelector('img')?.getAttribute('src')})));
 const framePlan=await(await context.request.get(base+'/exports/body/print-plan.json')).json();
 const expectedShown=Object.keys(framePlan.parts).map(key=>'body/'+key);
 for(const stream of ['body','leg','rig']){
  const bom=await(await context.request.get(base+`/exports/${stream}/bom.json`)).json();
  expectedShown.push(...(bom.made_to_order||[]).map(part=>stream+'/'+part.key));
 }
 const turretBom=await(await context.request.get(base+'/exports/turret/bench/bom.json')).json();
 expectedShown.push(...Object.keys(turretBom.ordered_to_drawing).map(key=>'turret/'+key));
 assert.deepEqual(shown.map(row=>row.key).sort(),expectedShown.sort(),'Every made-to-order and first-frame BOM row is shown');
 for(const row of shown){assert.ok(media[row.key]?.path,row.key+' has a scoped geometry image');assert.equal(new URL(row.src,base+'/designer/build.html').pathname,'/'+media[row.key].path,row.key);}
 for(const key of ['pa6-cf','petg','tpu95','tpu95-gyroid']){const img=page.locator('#orders tr[data-part-key="material/'+key+'"] img');if(await img.count())assert.equal(await img.getAttribute('src'),media[key].image_url,key);}
 const filament=page.locator('#orders tr[data-part-key="material/petg"]');await view('buy');await page.locator('#orders').getByRole('searchbox').fill(await filament.getAttribute('data-part-label'));
 await filament.locator('.thumb').scrollIntoViewIfNeeded();await filament.locator('.thumb.source').waitFor();assert.equal(await filament.locator('.thumb.source').getAttribute('href'),media.petg.source_url,'Unavailable remote photos retain their source link');
 assert.ok(photoFailure.intercepted>0&&photoFailure.failures.length>0,'Fallback follows an actual intercepted, failed image request');
 const modelLink=page.locator('#made a[data-model-preview]').first();await modelLink.waitFor();assert.ok((await modelLink.getAttribute('href')).includes('file-viewer.html?'));
 for(const [width,height] of [[320,568],[568,320],[390,844],[844,390]]){await page.setViewportSize({width,height});await page.locator('#made .cad-table-tools').scrollIntoViewIfNeeded();const layout=await page.evaluate(()=>({width:innerWidth,scroll:document.documentElement.scrollWidth,controls:[...document.querySelectorAll('#made .cad-table-tools input,#made .cad-table-tools select')].map(el=>({width:el.getBoundingClientRect().width,height:el.getBoundingClientRect().height}))}));assert.ok(layout.scroll<=width+1,JSON.stringify(layout));assert.ok(layout.controls.every(r=>r.height>=44&&r.width<=width),JSON.stringify(layout));await page.screenshot({path:`${out}/${engine.name()}-${width}x${height}.png`});}
 phase('strict phone sticky identity and status targets');await page.setViewportSize({width:320,height:568});await page.locator('#made tbody tr').first().scrollIntoViewIfNeeded();await page.evaluate(()=>{const scroll=document.querySelector('#made .cad-table-scroll');scroll.scrollLeft=scroll.scrollWidth;});const columns=await page.locator('#made table').evaluate(table=>({columns:table.querySelectorAll(':scope > colgroup > col').length,headers:table.tHead.rows[0].cells.length}));assert.equal(columns.columns,columns.headers,'Fixed table columns include every enhanced status header');
 const sticky=await page.locator('#made tbody tr').first().evaluate(row=>{const cell=row.querySelector('.cad-part-identity'),r=cell.getBoundingClientRect(),checks=[...row.querySelectorAll('.cad-status-check')].map(label=>{const r=label.getBoundingClientRect(),hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);return {x:r.x,right:r.right,height:r.height,width:r.width,reachable:label===hit||label.contains(hit)};});return {text:(cell.querySelector('b')||cell).innerText.trim(),x:r.x,right:r.right,checks};});assert.ok(sticky.text&&sticky.x>=0&&sticky.right<=160,JSON.stringify(sticky));assert.ok(sticky.checks.every(r=>r.height>=44&&r.width>=44&&r.x>=sticky.right-1&&r.right<=320&&r.reachable),JSON.stringify(sticky));await page.screenshot({path:`${out}/${engine.name()}-status-320.png`});
 // Small preparation pages must expose their primary inspection actions without
 // sideways scrolling. Page scrollWidth alone misses nested table clipping.
 phase('carrier preparation inspection actions');const fitReceipt=JSON.parse(await readFile(new URL('../../../hardware/exports/turret/carrier-insert-fit/receipt.json', import.meta.url),'utf8'));
 for(const width of [320,390,1440]){
  await page.setViewportSize({width,height:900});
  await page.goto(base+'/site/pages/research-carrier-insert-fit-readme-md.html?live=0');
  for(const name of Object.keys(fitReceipt.specimens)){
   const action=page.getByRole('link',{name:`Preview ${name}.step in 3D`,exact:true});
   // Do not use scrollIntoView: it can horizontally scroll an ancestor and
   // conceal the initial clipped-action defect this check is meant to catch.
   const verticalOnly=()=>action.evaluate(a=>window.scrollTo({left:0,top:a.getBoundingClientRect().top+scrollY-innerHeight/2,behavior:'instant'}));
   await verticalOnly();
   const placement=()=>action.evaluate(a=>{
    const r=a.getBoundingClientRect(),hit=document.elementFromPoint(r.x+r.width/2,r.y+r.height/2);let clipped=false,horizontallyScrolled=false;
    for(let parent=a.parentElement;parent;parent=parent.parentElement){
     horizontallyScrolled ||= parent.scrollLeft!==0;
     if(/^(auto|scroll|hidden|clip)$/.test(getComputedStyle(parent).overflowX)){
      const box=parent.getBoundingClientRect(),left=box.left+parent.clientLeft,right=left+parent.clientWidth;
      clipped ||= r.left<left||r.right>right;
     }
    }
    return {x:r.x,right:r.right,width:r.width,height:r.height,viewport:innerWidth,reachable:hit===a||a.contains(hit),clipped,horizontallyScrolled};
   });
   const accessible=r=>r.x>=0&&r.right<=r.viewport&&r.width>=44&&r.height>=44&&r.reachable&&!r.clipped&&!r.horizontallyScrolled;
   const baseline=await placement();assert.ok(accessible(baseline),JSON.stringify({name,width,...baseline}));
   if(width===320){
    const previous=await action.getAttribute('style');await action.evaluate(a=>a.style.transform='translateX(400px)');
    assert.equal(accessible(await placement()),false,'An offscreen primary action must fail even inside a contained page');
    await action.evaluate((a,value)=>value===null?a.removeAttribute('style'):a.setAttribute('style',value),previous);
    assert.ok(accessible(await placement()));
    // Keep the button inside the viewport but clip it inside a smaller scroll
    // ancestor. A horizontal automation helper would silently reveal it.
    const parentStyle=await action.evaluate(a=>a.parentElement.getAttribute('style'));
    // Keep original+preview siblings together so live link decoration does not
    // create an unrelated replacement action while the fixture is installed.
    await action.evaluate(a=>{const content=a.parentElement,wrapper=document.createElement('div');wrapper.dataset.testClip='';wrapper.style.cssText='display:block;width:120px;overflow-x:auto;white-space:nowrap';content.before(wrapper);wrapper.append(content);content.style.marginLeft='100px';content.style.width='max-content';});
    await verticalOnly();const nested=await placement();assert.equal(nested.clipped,true);assert.equal(nested.horizontallyScrolled,false);assert.equal(accessible(nested),false,'Nested clipping cannot be concealed by automation scrolling');
    await action.evaluate((a,value)=>{const content=a.parentElement,wrapper=content.parentElement;wrapper.replaceWith(content);value===null?content.removeAttribute('style'):content.setAttribute('style',value);},parentStyle);
    await verticalOnly();assert.ok(accessible(await placement()));
   }
  }
  await page.screenshot({path:`${out}/${engine.name()}-insert-fit-${width}.png`});
 }
 // Follow real portal preview links, then verify original parsers and native camera controls.
 await page.setViewportSize({width:1280,height:900});
 for(const file of ['/exports/body/post.stl','/exports/leg/cnc/output_adapter.step','/exports/turret/print/barrel.3mf']) {
  const dir=file.slice(0,file.lastIndexOf('/')+1);await page.goto(base+dir);
  const link=page.locator('a[data-model-preview]').filter({hasText:'Preview 3D'});
  const wanted=await link.evaluateAll((links,file)=>links.find(link=>new URL(link.href).searchParams.get('file')===file)?.getAttribute('href'),file);assert.ok(wanted);
  await page.locator('a[data-model-preview][href='+JSON.stringify(wanted)+']').click();
  await page.waitForFunction(()=>window.__fileViewer?.root.dataset.state==='ready',null,{timeout:120000});
  const geometry=await page.evaluate(()=>({triangles:window.__fileViewer.info.triangles,dimensions:window.__fileViewer.info.boundsMm,canvases:document.querySelectorAll('canvas').length}));assert.ok(geometry.triangles>0);assert.ok(geometry.dimensions.every(Number.isFinite));assert.equal(geometry.canvases,1);
  assert.equal(new URL(await page.getByRole('link',{name:'Download original',exact:true}).getAttribute('href'),base).pathname,file);
  const canvas=page.locator('.file-canvas canvas');await canvas.hover();
  const wheel=await page.evaluate(()=>{const s=window.__fileViewer.stage,radius=()=>s.camera.position.distanceTo(s.controls.target),before=radius(),event=new WheelEvent('wheel',{deltaY:100,bubbles:true,cancelable:true});s.renderer.domElement.dispatchEvent(event);return {before,after:radius(),prevented:event.defaultPrevented};});
  assert.equal(wheel.before,wheel.after,'Wheel input cannot jump the camera immediately');assert.equal(wheel.prevented,true);
  const expected=wheel.before*Math.exp(.013);
  await page.waitForFunction(expected=>{const s=window.__fileViewer.stage;return Math.abs(s.camera.position.distanceTo(s.controls.target)-expected)<expected*.00002;},expected);
  const zoom=await page.evaluate(()=>window.__fileViewer.stage.camera.position.distanceTo(window.__fileViewer.stage.controls.target));assert.ok(zoom>wheel.before&&zoom/wheel.before<1.03,'Wheel zoom remains a small increment');
  await page.mouse.wheel(0,-100);
  await page.waitForFunction(expected=>{const s=window.__fileViewer.stage;return Math.abs(s.camera.position.distanceTo(s.controls.target)-expected)<expected*.00003;},wheel.before);
  await page.getByRole('button',{name:'Front',exact:true}).click();await page.getByRole('button',{name:'Fit',exact:true}).click();
  await page.screenshot({path:`${out}/${engine.name()}-viewer-${file.split('.').pop()}.png`});
 }
 const stopped=await page.evaluate(async()=>{const v=window.__fileViewer;window.viewerTicks=0;v.stage.onFrame(()=>window.viewerTicks++);const frames=()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));await frames();v.stage.stop();const count=window.viewerTicks;await frames();const stopped=count===window.viewerTicks;v.stage.start();await frames();const resumed=window.viewerTicks>count;v.dispose();v.dispose();const final=window.viewerTicks;await frames();return {stopped,resumed,disposed:final===window.viewerTicks,canvases:document.querySelectorAll('canvas').length,lost:v.stage.renderer.getContext().isContextLost()};});assert.deepEqual(stopped,{stopped:true,resumed:true,disposed:true,canvases:0,lost:true});
 await context.close();
 phase('denied storage');const denied=await browser.newContext({viewport:{width:320,height:568}});await denied.addInitScript(()=>{sessionStorage.setItem('gyropup.prototype-notice','2026-10-29-v1');Object.defineProperty(window,'localStorage',{get(){throw new Error('Storage denied');}});});const blocked=await denied.newPage();blocked.on('pageerror',error=>errors.push(error.message));await blocked.goto(base+'/designer/build.html');await blocked.waitForFunction(()=>document.body.dataset.ready==='1');assert.match(await blocked.locator('.cad-progress-tools').textContent(),/Changes stay in this tab/);await denied.close();
 phase('first entry notice lifecycle');const firstEntry=await browser.newContext({viewport:{width:320,height:568}}),notice=await firstEntry.newPage();notice.on('pageerror',error=>errors.push(error.message));
 await notice.goto(base+'/designer/kit/file-viewer.html?file=%2Fexports%2Fbody%2Fpost.stl&back=%2Fdesigner%2Fbuild.html');
 await notice.locator('#prototype-notice-dialog[open]').waitFor();await notice.locator('#prototype-notice-ack').click();await notice.waitForFunction(()=>window.__fileViewer?.root.dataset.state==='ready');
 const reopen=notice.locator('.file-nav .prototype-notice-reopen');await reopen.waitFor();
 const placement=await reopen.evaluate(button=>{const r=button.getBoundingClientRect();return {height:r.height,width:r.width,left:r.left,right:r.right,top:r.top,bottom:r.bottom,enhanced:document.body.dataset.prototypeEnhanced,footerHidden:getComputedStyle(document.getElementById('prototype-notice-footer')).display==='none'};});assert.ok(placement.height>=44&&placement.width>=44&&placement.left>=0&&placement.right<=320&&placement.top>=0&&placement.bottom<=568,JSON.stringify(placement));assert.equal(placement.enhanced,'true');assert.equal(placement.footerHidden,true);
 await notice.evaluate(()=>window.noticeIdentity={viewer:window.__fileViewer,model:window.__fileViewer.model,scene:window.__fileViewer.stage.scene});await reopen.click();await notice.locator('#prototype-notice-dialog[open]').waitFor();await notice.locator('#prototype-notice-ack').click();
 assert.equal(await notice.evaluate(()=>window.noticeIdentity.viewer===window.__fileViewer&&window.noticeIdentity.model===window.__fileViewer.model&&window.noticeIdentity.scene===window.__fileViewer.stage.scene&&document.activeElement===document.querySelector('.file-nav .prototype-notice-reopen')&&sessionStorage.getItem('gyropup.prototype-notice')==='2026-10-29-v1'),true);
 await notice.screenshot({path:`${out}/${engine.name()}-viewer-phone-notice.png`});await firstEntry.close();
 // The home page's "What to print now" deep link lands on the card at phone and desktop widths (the card fills in after
 // the jump; scroll anchoring once left it 1,500 px above the screen on a phone), and every file has a download and a preview.
 for(const [width,height] of [[390,844],[1280,900]]){
  const deepContext=await browser.newContext({viewport:{width,height}});await deepContext.addInitScript(()=>sessionStorage.setItem('gyropup.prototype-notice','2026-10-29-v1'));
  const deep=await deepContext.newPage();deep.on('pageerror',error=>errors.push(error.message));await deep.setViewportSize({width,height});
  await deep.goto(base+'/designer/build.html#print-now');await deep.waitForFunction(()=>document.getElementById('print-now')?.dataset.ready==='1');
  await deep.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
  const box=await deep.locator('#print-now').evaluate(el=>{const r=el.getBoundingClientRect();return{top:r.top,bottom:r.bottom};});
  assert.ok(box.top>=0&&box.top<height*0.5,`#print-now starts on screen at ${width} px (top ${Math.round(box.top)})`);
  const card=await deep.locator('#print-now').evaluate(el=>({rows:el.querySelectorAll('tr[data-order]').length,downloads:el.querySelectorAll('a[download][href$=".stl"],a[download][href$=".3mf"]').length,previews:el.querySelectorAll('a[data-model-preview]').length}));
  assert.ok(card.rows>=10,'the print list has its steps');assert.ok(card.downloads>=card.rows,'every step has a file');
  await deep.waitForFunction(n=>document.querySelectorAll('#print-now a[data-model-preview]').length>=n,card.downloads);
  await deepContext.close();
 }
 phase('complete');assert.deepEqual(errors,[]);await writeFile(`${out}/${engine.name()}-report.json`,JSON.stringify({base,version,shared,printedKey,summaries,sticky,phases,pagination,photoFailure,publishedModels:inventory.files.length,guidePresentationModels:guidePresentationCount,currentPresentationModels:currentFiles.size,errors},null,2));console.log(`PASS ${engine.name()}: sortable semantic tables, fixed totals, shared persistent checklists, print status, atomic import/export, denied storage, ${inventory.files.length} original/preview mappings, real STL/STEP/3MF controls and stage disposal, and four phone layouts`);
}catch(error){
 const failure={status:'failed',error:String(error),phases,pagination,photoFailure,navigation,state:null,errors};
 await writeFile(`${out}/${engine.name()}-failed.json`,JSON.stringify(failure,null,2));
 failure.state=await page.evaluate(()=>({url:location.pathname+location.hash,ready:document.body.dataset.ready,documentState:document.readyState,visibility:document.visibilityState,focus:document.hasFocus(),active:document.activeElement?.tagName,scrollY,parts:document.querySelector('#parts')?.open})).catch(()=>null);
 await writeFile(`${out}/${engine.name()}-failed.json`,JSON.stringify(failure,null,2));
 await page.screenshot({path:`${out}/${engine.name()}-failure.png`,timeout:15000}).catch(()=>{});throw error;
}finally{await browser.close();}
