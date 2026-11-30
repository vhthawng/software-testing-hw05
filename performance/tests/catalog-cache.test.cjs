const test=require('node:test');
const assert=require('node:assert/strict');
const {catalogCacheMiddleware}=require('../../eshop-sut/backend/catalog-cache');
function request(method,path,body,{status=200,query={}}={}) {
  const result={headers:{},next:0};
  const res={statusCode:status,set:(k,v)=>result.headers[k]=v,json:value=>result.body=value};
  catalogCacheMiddleware({method,path,query},res,()=>{result.next++;if(body!==undefined)res.json(body);});
  return {...result,res};
}
test('cache expires after TTL and never serves errors',()=>{
  request('POST','/api/products',{id:1});
  request('GET','/api/products',[{id:1}]);
  assert.equal(request('GET','/api/products').headers['X-Catalog-Cache'],'HIT');
  const original=Date.now;const now=original();Date.now=()=>now+60001;
  try {assert.equal(request('GET','/api/products').headers['X-Catalog-Cache'],'MISS');} finally {Date.now=original;}
  request('GET','/api/products/999',{error:'fixture'},{status:500});
  assert.equal(request('GET','/api/products/999').headers['X-Catalog-Cache'],'MISS');
});
test('in-flight stale read cannot repopulate invalidated cache',()=>{
  request('POST','/api/products',{id:1});
  const old=request('GET','/api/products');
  request('PUT','/api/products/1',{message:'updated'});
  old.res.json([{id:1,name:'old'}]);
  assert.equal(request('GET','/api/products').headers['X-Catalog-Cache'],'MISS');
});
test('capacity evicts old entries and retains response type',()=>{
  request('POST','/api/products',{id:1});
  for(let i=1;i<=257;i++)request('GET','/api/products/'+i,{id:i,price:'17'});
  assert.equal(request('GET','/api/products/1').headers['X-Catalog-Cache'],'MISS');
  assert.equal(request('GET','/api/products/257').body.price,'17');
});
