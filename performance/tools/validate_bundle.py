"""Functional validation on the dedicated disposable B database; no load results."""
import concurrent.futures
import json
from pathlib import Path
import sqlite3
import time
import urllib.request
import urllib.error

ROOT=Path(__file__).resolve().parents[2]
events=[]
def request(method,path,body=None,token=None):
    data=None if body is None else json.dumps(body).encode()
    req=urllib.request.Request('http://127.0.0.1:3000'+path,data=data,method=method,headers={'Content-Type':'application/json',**({'Authorization':'Bearer '+token} if token else {})})
    try:res=urllib.request.urlopen(req,timeout=5)
    except urllib.error.HTTPError as e:res=e
    with res:return res.status,json.loads(res.read()),dict(res.headers)
def check(name,condition):
    assert condition,name
    events.append(name);print('PASS '+name,flush=True)
def run():
    _,a,_=request('GET','/api/products')
    _,_,h=request('GET','/api/products');check('catalog cache hit',h.get('X-Catalog-Cache')=='HIT')
    _,created,_=request('POST','/api/products',dict(name='Validation product',price=17,description='',imageUrl='',category_id=1));pid=created['id']
    _,items,h=request('GET','/api/products');check('create invalidates list',h.get('X-Catalog-Cache')=='MISS' and any(p['id']==pid for p in items))
    request('GET',f'/api/products/{pid}')
    request('PUT',f'/api/products/{pid}',dict(name='Changed',price=19,description='',imageUrl='',category_id=1))
    _,p,h=request('GET',f'/api/products/{pid}');check('update invalidates detail',h.get('X-Catalog-Cache')=='MISS' and int(p['price'])==19)
    request('DELETE',f'/api/products/{pid}')
    _,p,h=request('GET',f'/api/products/{pid}');check('delete does not cache empty product',p=={})
    _,_,h=request('GET',f'/api/products/{pid}');check('missing product remains MISS',h.get('X-Catalog-Cache')=='MISS')
    _,admin,_=request('POST','/api/login',dict(email='admin@eshop.com',password='Admin123!'));at=admin['token']
    request('GET','/api/categories');_,created_category,_=request('POST','/api/categories',dict(name='Validation'),at);cid=created_category['id']
    _,cats,h=request('GET','/api/categories');check('category mutation invalidates',h.get('X-Catalog-Cache')=='MISS' and any(c['name']=='Validation' for c in cats))
    request('PUT',f'/api/categories/{cid}',dict(name='Renamed'),at)
    _,cats,h=request('GET','/api/categories');check('category update invalidates',h.get('X-Catalog-Cache')=='MISS' and any(c['name']=='Renamed' for c in cats))
    request('DELETE',f'/api/categories/{cid}',token=at)
    _,cats,h=request('GET','/api/categories');check('category delete invalidates',h.get('X-Catalog-Cache')=='MISS' and all(c['id']!=cid for c in cats))
    request('GET','/api/products');_,imp,_=request('POST','/api/admin/import-products',dict(products=[dict(name='Imported',price=20,category_id=1),{}]),at)
    _,items,h=request('GET','/api/products');check('partial import invalidates',imp['inserted']==1 and h.get('X-Catalog-Cache')=='MISS' and any(p['name']=='Imported' for p in items))
    _,_,h=request('GET','/api/products?search=iPhone');check('search bypasses cache','X-Catalog-Cache' not in h)
    tokens=[]
    for n in range(2):
        email=f'bundle.validation.{time.time_ns()}.{n}@example.com';request('POST','/api/register',dict(name='Validation',email=email,password='Perf2026!Pass'))
        _,r,_=request('POST','/api/login',dict(email=email,password='Perf2026!Pass'));tokens.append(r['token'])
    item=dict(id=1,quantity=1,price=30000000)
    for token in tokens:request('POST','/api/cart',item,token)
    db=sqlite3.connect(ROOT/'eshop-sut/backend/database.sqlite',timeout=3)
    db.execute("CREATE TRIGGER validation_fail BEFORE INSERT ON orders WHEN NEW.shipping_address='FAIL' BEGIN SELECT RAISE(ABORT,'validation failure'); END");db.commit()
    try:
        status,_,_=request('POST','/api/checkout',dict(total_amount=30000000,shipping_address='FAIL'),tokens[0])
        _,cart,_=request('GET','/api/cart',token=tokens[0]);check('failed checkout preserves cart',status==500 and len(cart)==1)
    finally:db.execute('DROP TRIGGER validation_fail');db.commit()
    db.execute('BEGIN IMMEDIATE')
    with concurrent.futures.ThreadPoolExecutor() as pool:
        pending=pool.submit(request,'POST','/api/checkout',dict(total_amount=30000000,shipping_address='OK'),tokens[0])
        time.sleep(.15);request('POST','/api/cart',dict(id=2,quantity=1,price=40000000),tokens[0]);db.commit()
        check('checkout completes after writer lock',pending.result()[0]==200)
    _,cart,_=request('GET','/api/cart',token=tokens[0]);check('concurrent new item preserved',len(cart)==1 and cart[0]['id']==2)
    _,other,_=request('GET','/api/cart',token=tokens[1]);check('other user cart isolated',len(other)==1 and other[0]['id']==1)
    request('POST','/api/checkout',dict(total_amount=40000000,shipping_address='OK'),tokens[0])
    _,cart,_=request('GET','/api/cart',token=tokens[0]);check('successful checkout clears purchased items',cart==[])
    db.close()
    (ROOT/'evidence/optimization/functional-validation.json').write_text(json.dumps(dict(passed=events,scope='Disposable validation session, excluded from performance raw'),indent=2))
if __name__=='__main__':run()
