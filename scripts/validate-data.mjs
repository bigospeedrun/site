import { readFileSync, realpathSync, lstatSync } from 'node:fs';
import { resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHash } from 'node:crypto';
import assert from 'node:assert/strict';
import Ajv from 'ajv/dist/2020.js';
import {factorKey,overheadKey,SAT_BOUNDS,TAPE_BOUNDS} from '../src/lib/overhead.ts';

export function validateData(directory,{artifacts=true}={}) {
 const root=realpathSync(directory);
 const safePath=path=>{
  assert(typeof path==='string' && !path.split('/').some(p=>p==='..'||p==='.'), 'Invalid bundle path');
  const full=resolve(root,path);
  assert(full.startsWith(root+sep) && !lstatSync(full).isSymbolicLink() && realpathSync(full).startsWith(root+sep), 'Bundle path escapes root');
  return full;
 };
 const read=name=>JSON.parse(readFileSync(safePath(name),'utf8'));
 const ajv=new Ajv({strict:false,allErrors:true});
 ajv.addFormat('date',/^\d{4}-\d{2}-\d{2}$/);
 ajv.addFormat('date-time',s=>/^\d{4}-\d{2}-\d{2}T.*(?:Z|[+-]\d{2}:\d{2})$/.test(s)&&Number.isFinite(Date.parse(s)));
 ajv.addFormat('uri',s=>{try{return Boolean(new URL(s).protocol)}catch{return false}});
 const check=(data,name)=>{
  const schema=JSON.parse(readFileSync(new URL(`./schemas/${name}-v1.json`,import.meta.url),'utf8'));
  const valid=ajv.compile(schema);
  assert(valid(data),`${name}: ${ajv.errorsText(valid.errors)}`);
 };
 const registry=read('registry.json');check(registry,'registry');
 // No observed or updated time (our own clocks) may lie after the build time (5 minutes of clock slack): the page footer shows the newest one.
 const latest=Date.now()+5*60_000;
 const notFuture=(value,what)=>{if(value!=null)assert(Date.parse(value)<=latest,`${what} is in the future: ${value}`)};
 notFuture(registry.updated_at,'registry updated_at');
 for(const name of ['submissions','chart-cross-check'])check(read(name+'.json'),name);
 for(const entry of registry.problems){
  assert(/^[a-z0-9-]+\.json$/.test(entry.data_file),'Invalid data filename');
  const data=read(entry.data_file);check(data,'problem');
  assert.equal(data.problem_id,entry.problem_id);
  notFuture(data.updated_at,`${entry.data_file} updated_at`);
  // A model that carries another reads that model's rows onto its board (data/validate.py checks the rows and the score).
  for(const id of entry.carries??[])assert(registry.problems.some(other=>other.problem_id===id&&other.slug===entry.slug&&!other.carries),'Unknown carried model');
  assert.equal(new Set(data.records.map(r=>r.id)).size,data.records.length,'Duplicate records');
  for(const record of data.records){
   assert(data.record_metadata[record.id],'Missing record metadata');
   notFuture(record.site_observed_at,`${entry.data_file} ${record.id} site_observed_at`);
   // submitted_at can come from an outside committer clock (refresh.py): warn, never fail the pipeline.
   if(record.submitted_at&&Date.parse(record.submitted_at)>latest)console.warn(`Warning: ${entry.data_file} ${record.id} submitted_at is in the future: ${record.submitted_at}`);
   if(artifacts){
   const raw=readFileSync(safePath(record.artifact.path));
   assert.equal(createHash('sha256').update(raw).digest('hex'),record.artifact.sha256,'Artifact hash mismatch');
   }
   assert(!data.record_metadata[record.id].site_badge,'Unreviewed site badge');
   // l_constant, the c of L_N[theta, c], ranks rows of one theta on the randomized integer factoring board only (data/validate.py).
   // rate_constant, the C of a rate row on the exact DFT board only (Nil, Ask 97536155; data/validate.py).
   if(record.rate_constant!==undefined){
    assert.equal(entry.slug,'exact-dft','rate_constant is only for the exact DFT board');
    assert.ok(record.score==='1/2'&&record.score_relation==='strict-upper-bound','rate_constant needs score 1/2 with relation strict-upper-bound');
    assert.equal(record.l_constant,undefined,'a row has both l_constant and rate_constant');
    const [n,d=1n]=record.rate_constant.split('/').map(BigInt);const gcd=(a,b)=>b?gcd(b,a%b):a;
    assert(d!==1n||!record.rate_constant.includes('/'),'rate_constant: write an integer without /1');
    assert.equal(gcd(n,d),1n,'rate_constant is not in lowest terms');
   }
   // k_exponent and k_relation, the k of a k row on the exact DFT board only (Nil, Ask 3a41d3fe; data/validate.py check_k_exponent).
   if(record.k_exponent!==undefined||record.k_relation!==undefined){
    assert.equal(entry.slug,'exact-dft','k_exponent is only for the exact DFT board');
    assert.ok(record.k_exponent!==undefined&&record.k_relation!==undefined,'k_exponent and k_relation go together');
    assert.ok(record.score==='1/2'&&record.score_relation==='strict-upper-bound','k_exponent needs score 1/2 with relation strict-upper-bound');
    assert.ok(record.rate_constant===undefined&&record.l_constant===undefined,'a row has k_exponent and another third key');
    assert.ok(['attained','endpoint'].includes(record.k_relation),'k_relation is not attained or endpoint');
    const [n,d=1n]=record.k_exponent.split('/').map(BigInt);const gcd=(a,b)=>b?gcd(b,a%b):a;
    assert(d!==1n||!record.k_exponent.includes('/'),'k_exponent: write an integer without /1');
    assert.equal(gcd(n,d),1n,'k_exponent is not in lowest terms');
    assert(n>0n||record.k_relation==='endpoint','an attained k = 0 is refused: (log log n)^0 = 1, so the bound is O(n sqrt(log n)), the attained row at 1/2. Store it as score 1/2 with relation attained and no k');
   }
   // overhead, the bound text of a full running time on the matrix multiplication, integer multiplication and 3-SAT boards only (Nil,
   // Ask 7fbff652, 2026-12-31 and 2027-01-01; data/validate.py check_overhead).
   if(record.overhead!==undefined){
    const score={'matrix-multiplication':'9/4','integer-multiplication':'1/2','3sat':'1/2'}[entry.slug];
    assert.ok(score,'overhead is only for the matrix multiplication, integer multiplication and 3-SAT boards');
    assert.ok(record.score===score&&record.score_relation==='attained',`overhead needs score ${score} with relation attained`);
    assert.ok(['k_exponent','k_relation','rate_constant','l_constant'].every(field=>record[field]===undefined),'a row has overhead and another third key');
    const fixed={'integer-multiplication':TAPE_BOUNDS,'3sat':SAT_BOUNDS}[entry.slug];
    if(fixed)assert.ok(fixed.includes(record.overhead),'overhead is not a bound of this board');
    else overheadKey(record.overhead);
   }
   // factor, the factor behind the power on 3SUM, APSP and Subset Sum (data/validate.py check_factor).
   if(record.factor!==undefined){
    assert.ok(['3sum','apsp','subset-sum'].includes(entry.slug),'factor is only for the 3SUM, APSP and Subset Sum boards');
    assert.ok(record.score_relation==='attained'&&record.kind!=='baseline','factor needs relation attained, on a row that is not the baseline');
    assert.ok(['overhead','k_exponent','k_relation','rate_constant','l_constant'].every(field=>record[field]===undefined),'a row has factor and another third key');
    assert.notEqual(data.record_metadata[record.id].site_tier,'verified','the verifier does not read a factor yet');
    factorKey(record.factor);
   }
   if(record.l_constant!==undefined){
    assert.equal(entry.slug,'integer-factoring-randomized','l_constant is only for the randomized integer factoring board');
    const [n,d=1n]=record.l_constant.split('/').map(BigInt);const gcd=(a,b)=>b?gcd(b,a%b):a;
    assert(d!==1n||!record.l_constant.includes('/'),'l_constant: write an integer without /1');
    assert.equal(gcd(n,d),1n,'l_constant is not in lowest terms');
   }
  }
 }
 console.log('Validated bundle schemas and record identities'+(artifacts?', plus artifact hashes.':'.'));
 return registry;
}
if(process.argv[1]===fileURLToPath(import.meta.url))validateData(process.argv[2]??'data');
