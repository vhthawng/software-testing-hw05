const entries = new Map();
const epochs = {products:0,categories:0};
const stats = {hits:0,misses:0,evictions:0,invalidations:0};
const TTL=60000, LIMIT=256;
function invalidate(group) {
  epochs[group]++;
  for(const [key,value] of entries) if(value.group===group) entries.delete(key);
  stats.invalidations++;
}
function catalogCacheMiddleware(req,res,next) {
  const group=req.path.startsWith('/api/categories') ? 'categories' : 'products';
  const eligible=req.method==='GET' && (req.path==='/api/categories' || (req.path==='/api/products' && !req.query.search) || /^\/api\/products\/[1-9][0-9]*$/.test(req.path));
  const mutation=['POST','PUT','DELETE'].includes(req.method) && (/^\/api\/(products|categories)(\/[^/]+)?$/.test(req.path) || req.path==='/api/admin/import-products');
  if(!eligible && !mutation) return next();
  const key=req.path, epoch=epochs[group], now=Date.now();
  if(eligible) {
    for(const [k,v] of entries) if(v.expires<=now) entries.delete(k);
    const entry=entries.get(key);
    if(entry) { stats.hits++; res.set('X-Catalog-Cache','HIT'); return res.json(JSON.parse(entry.body)); }
    stats.misses++; res.set('X-Catalog-Cache','MISS');
  }
  const send=res.json;
  res.json=function(body) {
    if(res.statusCode>=200 && res.statusCode<300) {
      if(mutation && !(body && body.error) && (req.path!=='/api/admin/import-products' || body.inserted>0)) invalidate(group);
      if(eligible && epochs[group]===epoch && body && (Array.isArray(body) || Object.keys(body).length>0)) {
        if(entries.size>=LIMIT) { entries.delete(entries.keys().next().value); stats.evictions++; }
        entries.set(key,{group,body:JSON.stringify(body),expires:Date.now()+TTL});
      }
    }
    return send.call(this,body);
  };
  next();
}
setInterval(()=>console.log(JSON.stringify({type:'catalog-cache',...stats,entries:entries.size,ttl_ms:TTL,limit:LIMIT})),60000).unref();
module.exports={catalogCacheMiddleware};
