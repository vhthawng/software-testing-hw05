"""Isolated functional probes; requests here are excluded from k6 smoke metrics."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,csv,json,sqlite3,time
from urllib.request import Request,urlopen
from urllib.error import HTTPError

ROOT=Path(__file__).resolve().parents[2]
BASE='http://127.0.0.1:3000'

def request(path,body=None,token=None):
    headers={'Content-Type':'application/json'}
    if token: headers['Authorization']='Bearer '+token
    req=Request(BASE+path,data=None if body is None else json.dumps(body).encode(),headers=headers)
    try:
        response=urlopen(req,timeout=5);status=response.status;data=json.load(response)
    except HTTPError as error:status=error.code;data=json.load(error)
    return status,data

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    events=[]
    def save(): (args.output/'probe-results.json').write_text(json.dumps({'excluded_from_smoke':True,'events':events},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    def event(label,status,data):
        events.append({'at_utc':datetime.now(timezone.utc).isoformat(),'label':label,'status':status,'data':data});save();print(label,status,flush=True)
    with (ROOT/'performance/data/smoke.csv').open(encoding='utf-8',newline='') as f:customer=next(csv.DictReader(f))
    status,login=request('/api/login',{'email':customer['email'],'password':customer['password']})
    assert status==200
    status,cart=request('/api/cart',token=login['token']);event('cart_after_successful_smoke_checkout',status,cart)
    status,orders=request('/api/orders/my-orders',token=login['token']);event('order_persisted_for_same_user',status,orders)
    # Fresh account dedicated to lockout; never use this identity for load tests.
    email=f'probe.lockout.{time.time_ns()}@example.com';password='ProbePass2026!'
    status,created=request('/api/register',{'name':'Phase 3 lockout probe','email':email,'password':password});assert status==200
    user_id=created['id'];event('dedicated_lockout_account_registered',status,{'user_id':user_id,'email':email})
    def dbstate():
        with sqlite3.connect((ROOT/'eshop-sut/backend/database.sqlite').as_uri()+'?mode=ro',uri=True) as db:
            row=db.execute('SELECT login_attempts,locked_until FROM users WHERE id=?',(user_id,)).fetchone()
        return {'login_attempts':row[0],'locked_until':row[1]}
    for index in [1,2]:
        status,data=request('/api/login',{'email':email,'password':'WrongPass2026!'})
        time.sleep(.1);event(f'wrong_password_{index}',status,{'response':data,'db_state':dbstate()})
    origin=time.monotonic()
    for seconds in [0,31,181]:
        while time.monotonic()-origin<seconds:time.sleep(max(0,min(.5,seconds-(time.monotonic()-origin))))
        status,data=request('/api/login',{'email':email,'password':password})
        time.sleep(.1)
        event(f'correct_password_at_{seconds}s',status,{'elapsed_seconds':time.monotonic()-origin,'response':{'error':data.get('error'),'token_present':bool(data.get('token'))},'db_state':dbstate()})
    assert events[-1]['status']==200,'Lockout did not recover within the tested window'

if __name__=='__main__':main()
