'use strict';
const assert=require('node:assert/strict');
const {project,statistics}=require('../web/dance-overview.js');
const t=Date.parse('2026-12-08T19:10:00+08:00')/1000;
const base={model:'m',stage:'首轮编舞',firstHttp:2,elapsed:22,started:t-120};
const a={...base,order:0,provider:'A',state:'repair',api:true,issue:'validation'};
const b={...base,order:1,provider:'B',state:'pass',api:true,stage:'兜底编舞',started:t-80};
const c={...base,order:0,provider:'B',state:'error',api:false,issue:'timeout'};
const first={...base,order:0,provider:'A',state:'pass',api:true};
const records=[{id:'fallback',created:t-140,first:0,calls:[a,b],status:'ready'},
 {id:'timeout',created:t-120,first:0,calls:[c],status:'failed'},
 {id:'first',created:t-150,first:0,calls:[first],status:'ready'},
 {id:'lost',created:t-90000,first:null,calls:[],status:'unknown',partial:true}];
const data={records,observed:t,active:{provider:'A',model:'m'}};
const all=project(data,'7d');
assert.deepEqual(all.metric.api,{ok:3,n:4});
assert.deepEqual(all.metric.first,{ok:1,n:3});
assert.deepEqual(all.metric.final,{ok:2,n:3});
assert.equal(all.metric.p95,null);
assert.equal(all.slots.some(slot=>slot.req.length===0),true);
const backup=project(data,'24h','["B","m"]');
assert.deepEqual(backup.metric.api,{ok:1,n:2});
assert.deepEqual(backup.metric.first,{ok:0,n:1});
assert.deepEqual(backup.metric.final,{ok:0,n:1}); // backup rescue isn't attributed to backup's initial dispatch
assert.deepEqual(project(data,'7d','["*","m"]',null,false,'ready').list.map(r=>r.id),['fallback','first']);
assert.deepEqual(project(data,'7d','',null,true).list.map(r=>r.id),['fallback','timeout','lost']);
const issue=all.slots.find(s=>s.issues.validation);
assert.deepEqual(project(data,'7d','',{at:issue.at,issue:'validation'}).list.map(r=>r.id),['fallback']);
const twenty=Array.from({length:20},(_,i)=>({q:{elapsed:i+1,firstSdk:(i+1)*2},r:{first:null}}));
const percentiles=statistics(twenty,[]);assert.equal(percentiles.p95,19);assert.equal(percentiles.sdk95,38);assert.equal(percentiles.http95,null);
console.log('PASS: cross-channel attribution, missing denominators, 24h window, filtered charts, sample thresholds');
