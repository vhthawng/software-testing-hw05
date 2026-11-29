import http from 'k6/http';
import exec from 'k6/execution';
import {check,sleep} from 'k6';
import {SharedArray} from 'k6/data';
import {Counter,Rate,Trend} from 'k6/metrics';
import {parseCustomers,customerAt} from './csv.js';
import {runPurchase} from './new-customer-core.js';
import {phaseAt} from '../config/profiles.js';

const started=new Counter('workflow_started'), completed=new Counter('purchase_completed');
const purchaseRate=new Rate('purchase_completion_rate'), correctness=new Rate('business_correct_rate');
const duration=new Trend('workflow_duration',true), active=new Trend('workflow_active_duration',true);
const failures=new Counter('step_failures'), scriptErrors=new Counter('script_errors'), dataErrors=new Counter('dataset_errors');
const names={register:'POST /api/register',login:'POST /api/login',categories:'GET /api/categories',products:'GET /api/products',product_detail:'GET /api/products/:id',cart_add:'POST /api/cart',cart_before:'GET /api/cart before',checkout:'POST /api/checkout',order_history:'GET /api/orders/my-orders',cart_after:'GET /api/cart after'};
const base=__ENV.BASE_URL || 'http://127.0.0.1:3000';
if(!/^https?:\/\//.test(base)) throw new Error('Invalid BASE_URL');
http.setResponseCallback(http.expectedStatuses(200));

export function makeWorkflow(config) {
  const customers=new SharedArray(`customers-${config.kind}`,()=>parseCustomers(open(import.meta.resolve(`../data/${config.kind}.csv`))));
  return function () {
    const phase=()=>phaseAt(config.plan,(Date.now()-exec.scenario.startTime)/1000);
    started.add(1,{phase:phase()}); scriptErrors.add(0);dataErrors.add(0);
    let result;
    try {
      const customer=customerAt(customers,exec.scenario.iterationInTest);
      result=runPurchase(customer,{
        now:()=>Date.now(),
        pause:seconds=>sleep(seconds*(.8+Math.random()*.4)),
        request:(step,method,path,payload,token)=>http.request(method,base+path,payload===undefined ? null : JSON.stringify(payload),{
          headers:{'Content-Type':'application/json',...(token ? {Authorization:`Bearer ${token}`} : {})},
          timeout:'5s',redirects:0,tags:{name:names[step],step,operation:method==='GET' ? 'read' : 'write',phase:phase()},
        }),
        observe:(step,ok,reason)=>{
          check(ok,{[`${step}: ${reason}`]:value=>value},{step,phase:phase()});
          if(!ok) failures.add(1,{step,reason,phase:phase()});
        },
      });
    } catch(error) {
      const exhausted=error.message==='dataset_exhausted';
      (exhausted ? dataErrors : scriptErrors).add(1);
      failures.add(1,{step:'allocation',reason:exhausted ? 'dataset_exhausted' : 'script_exception',phase:phase()});
      purchaseRate.add(false,{phase:phase()}); correctness.add(false,{phase:phase()});
      duration.add(0,{phase:phase()});active.add(0,{phase:phase()});
      exec.test.abort(exhausted ? 'Customer CSV exhausted; do not recycle rows' : 'Workflow script error');
      return;
    }
    const tags={phase:phase()};
    purchaseRate.add(result.purchased,tags);correctness.add(result.correct,tags);
    if(result.purchased) completed.add(1,tags);
    duration.add(result.durationMs,tags);active.add(result.activeDurationMs,tags);
    if(result.failure && result.failure.step==='script') scriptErrors.add(1);
  };
}
export function authorizeRun() {
  if(__ENV.RUN_AUTHORIZED!=='1') throw new Error('Set RUN_AUTHORIZED=1 only for the selected test run; inspect does not need it');
}
export function saveSummary(data) {
  const text=JSON.stringify(data,null,2)+'\n';
  if(!__ENV.OUTPUT_DIR) return {stdout:text};
  return {stdout:text,[`${__ENV.OUTPUT_DIR}/summary.json`]:text};
}
