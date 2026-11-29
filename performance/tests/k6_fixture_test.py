"""Run the actual k6 adapter against a synthetic localhost fixture, not EShop."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import json
import subprocess
import threading

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'evidence/phase2/fixture'
MODE='success'
REQUESTS=[]
EMAIL=''
ADDRESS=''

class Handler(BaseHTTPRequestHandler):
    def handle_request(self):
        global EMAIL,ADDRESS
        payload=json.loads(self.rfile.read(int(self.headers.get('Content-Length',0))) or '{}')
        REQUESTS.append((self.command,self.path))
        path=self.path
        if path=='/api/register': EMAIL=payload['email'];body={'id':10}
        elif path=='/api/login':
            body={'user':{'id':10,'email':EMAIL}}
            if MODE!='missing_token':body['token']='fixture-token'
        elif path=='/api/categories':body=[{'id':1}]
        elif path=='/api/products':body=[{'id':1}]
        elif path=='/api/products/1':body={'id':1,'name':'Fixture','price':30,'category_id':1}
        elif path=='/api/cart' and self.command=='POST':body={'message':'Added to cart'}
        elif path=='/api/cart':
            after=any(p=='/api/checkout' for _,p in REQUESTS)
            body=[] if after and MODE=='success' else [{'id':1,'price':30,'quantity':1}]
        elif path=='/api/checkout': ADDRESS=payload['shipping_address'];body={'orderId':50}
        elif path=='/api/orders/my-orders':body=[{'id':50,'user_id':10,'total_amount':30,'status':'pending','shipping_address':ADDRESS}]
        else: raise AssertionError(path)
        if path in ('/api/cart','/api/checkout','/api/orders/my-orders'):
            assert self.headers.get('Authorization')=='Bearer fixture-token'
        data=json.dumps(body).encode()
        self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    do_GET=handle_request
    do_POST=handle_request
    def log_message(self,*args):pass

def main():
    global MODE,REQUESTS
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    results=[]
    try:
        for mode,code,count,purchased,correct in [('success',0,10,1,1),('uncleared_cart',99,10,1,0),('missing_token',99,2,0,0)]:
            MODE=mode;REQUESTS=[]
            out=OUT/mode;out.mkdir(parents=True,exist_ok=True)
            command=['k6','run','--quiet','--no-usage-report','--out',f'json={out / "raw.ndjson"}',
                '-e','RUN_AUTHORIZED=1','-e',f'BASE_URL=http://127.0.0.1:{server.server_port}',
                '-e',f'OUTPUT_DIR={out.as_posix()}',str(ROOT/'performance/tests/fixture-entry.js')]
            run=subprocess.run(command,cwd=ROOT,capture_output=True,text=True,timeout=30)
            (out/'console.log').write_text(run.stdout+run.stderr,encoding='utf-8')
            assert run.returncode==code,(mode,run.returncode,run.stdout,run.stderr)
            assert len(REQUESTS)==count,(mode,REQUESTS)
            points=[r for r in map(json.loads,(out/'raw.ndjson').read_text().splitlines()) if r.get('type')=='Point']
            def values(metric):return [p['data']['value'] for p in points if p['metric']==metric]
            assert sum(values('workflow_started'))==1
            assert values('purchase_completion_rate')==[purchased]
            assert values('business_correct_rate')==[correct]
            assert len(values('workflow_duration'))==1 and len(values('workflow_active_duration'))==1
            assert sum(values('http_reqs'))==count
            assert (out/'summary.json').is_file()
            results.append({'fixture':mode,'exit_code':run.returncode,'http_requests':count,'purchase_completion_rate':purchased,'business_correct_rate':correct,'passed':True})
            print('PASS',mode,'exit',code,'requests',count)
    finally:
        server.shutdown();server.server_close();thread.join()
    (OUT/'results.json').write_text(json.dumps({'synthetic_fixture_only':True,'sut_test':False,'cases':results},indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':main()
