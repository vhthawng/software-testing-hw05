import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {runPurchase} from '../workflows/new-customer-core.js';
import {parseCustomers,customerAt} from '../workflows/csv.js';
import {profile,phaseAt} from '../config/profiles.js';

const customer={name:'Test',email:'test@example.com',password:'GoodPass2026!',shipping_address:'123 Test',product_id:'1',quantity:'1'};
function fixture(change={}) {
  let clock=0; const calls=[], observed=[];
  const bodies={register:{id:10},login:{token:'fixture-token',user:{id:10,email:customer.email}},categories:[{id:1}],products:[{id:1}],product_detail:{id:1,name:'Product',price:30,category_id:1},cart_add:{message:'Added to cart'},cart_before:[{id:1,quantity:1,price:30}],checkout:{orderId:50},order_history:[{id:50,user_id:10,total_amount:30,status:'pending',shipping_address:customer.shipping_address}],cart_after:[]};
  const result=runPurchase(customer,{now:()=>clock,pause:s=>{clock+=s*1000;},observe:(...args)=>observed.push(args),request:(step,method,path,payload,token)=>{
    clock+=10;calls.push({step,method,path,payload,token});
    return change[step] || {status:200,body:JSON.stringify(bodies[step])};
  }});
  return {result,calls,observed};
}
test('complete purchase correlates user/token/order and records time',()=>{
  const {result,calls}=fixture();assert.equal(calls.length,10);assert.equal(result.purchased,true);assert.equal(result.correct,true);
  assert.equal(result.durationMs,4100);assert.equal(result.activeDurationMs,100);
  assert.equal(calls.find(c=>c.step==='checkout').payload.total_amount,30);
  assert.equal(calls.find(c=>c.step==='checkout').token,'fixture-token');
});
test('HTTP 200 with missing login token stops before any cart/checkout',()=>{
  const {result,calls}=fixture({login:{status:200,body:JSON.stringify({user:{id:10,email:customer.email}})}});
  assert.equal(result.purchased,false);assert.equal(result.failure.reason,'missing_token');assert.equal(calls.length,2);
});
test('wrong login user is rejected',()=>{
  const {result,calls}=fixture({login:{status:200,body:JSON.stringify({token:'x',user:{id:11,email:customer.email}})}});
  assert.equal(result.failure.reason,'wrong_user');assert.equal(calls.length,2);
});
test('403 is recorded as forbidden/lockout without retry',()=>{
  const {result,calls}=fixture({login:{status:403,body:'{"error":"locked"}'}});
  assert.equal(result.failure.reason,'forbidden_or_lockout');assert.equal(calls.length,2);
});
test('non-JSON error and malformed success bodies are classified',()=>{
  assert.equal(fixture({register:{status:500,body:'<html>DB error</html>'}}).result.failure.reason,'http_status');
  assert.equal(fixture({register:{status:200,body:'<html>broken</html>'}}).result.failure.reason,'malformed_json');
});
test('HTTP 200 empty product never reaches checkout',()=>{
  const {result,calls}=fixture({product_detail:{status:200,body:'{}'}});
  assert.equal(result.purchased,false);assert.equal(calls.some(c=>c.step==='checkout'),false);
});
test('wrong cart prevents creating an order',()=>{
  const {result,calls}=fixture({cart_before:{status:200,body:'[]'}});
  assert.equal(result.failure.reason,'wrong_cart');assert.equal(calls.some(c=>c.step==='checkout'),false);
});
test('history must contain the new order with correct owner/total/address/status',()=>{
  for(const body of [[],[{id:50,user_id:99}],[{id:50,user_id:10,total_amount:999,status:'pending',shipping_address:customer.shipping_address}]]) {
    assert.equal(fixture({order_history:{status:200,body:JSON.stringify(body)}}).result.purchased,false);
  }
});
test('uncleared cart exposes functional failure while purchase stays completed',()=>{
  const {result,calls}=fixture({cart_after:{status:200,body:'[{"id":1,"quantity":1}]'}});
  assert.equal(result.purchased,true);assert.equal(result.correct,false);assert.equal(calls.length,10);
  assert.equal(result.failures.at(-1).reason,'cart_not_cleared');
});
test('HTTP failure after order verification still fails correctness',()=>{
  const {result}=fixture({cart_after:{status:500,body:'error'}});
  assert.equal(result.purchased,true);assert.equal(result.correct,false);
});
test('CSV supports commas/newlines/escaped quotes, validates password and no wrap',()=>{
  const header='row_id,name,email,password,shipping_address,product_id,quantity\r\n';
  const rows=parseCustomers(header+'1,"A, ""B""",a@example.com,GoodPass2026!,"Street\nTwo",1,1\r\n\r\n');
  assert.equal(rows[0].name,'A, "B"');assert.equal(rows[0].shipping_address,'Street\nTwo');
  assert.throws(()=>customerAt(rows,1),/exhausted/);assert.throws(()=>parseCustomers(header+'1,A,a@example.com,weak,x,1,1'),/password/);
  assert.throws(()=>parseCustomers(header+'1,"broken'),/Unterminated/);
});
test('all prepared CSVs parse using the exact parser used by k6',()=>{
  for(const [scenario,count] of Object.entries({smoke:100,calibration:2000,load:5000,stress:15000,spike:6000,soak:40000})) {
    assert.equal(parseCustomers(fs.readFileSync(new URL(`../data/${scenario}.csv`,import.meta.url),'utf8')).length,count);
  }
});
test('profiles match planned durations, arrivals and VU caps',()=>{
  for(const [kind,seconds,starts] of [['load',660,3030],['stress',690,11625],['spike',400,4200],['calibration',420,1110],['soak',900,31155]]) {
    const p=profile(kind,{SOAK_RATE:'40'});
    assert.equal(p.plan.reduce((n,s)=>n+s[0],0),seconds);
    assert.equal(p.plan.reduce((n,s)=>n+s[0]*(s[1]+s[2])/2,0),starts);
    assert.ok(p.options.scenarios[kind].maxVUs<=256);
    assert.ok(Object.values(p.options.thresholds).flat().every(t=>typeof t==='string'));
  }
  assert.equal(phaseAt(profile('load').plan,120),'measurement');assert.equal(phaseAt(profile('load').plan,660),'drain');
  assert.throws(()=>profile('load',{BASE_RATE:'99'}));assert.throws(()=>profile('soak',{SOAK_RATE:'NaN'}));
});
