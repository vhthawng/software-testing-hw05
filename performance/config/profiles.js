export const SCENARIOS = ['smoke','calibration','load','stress','spike','soak'];
function positive(value, fallback, max) {
  const n=value===undefined ? fallback : Number(value);
  if (!Number.isFinite(n) || n<=0 || n>max || !Number.isInteger(n*10)) throw new Error('Invalid rate; use 0.1 increments within limits');
  return n;
}
export function profile(kind, env={}) {
  if (!SCENARIOS.includes(kind)) throw new Error('Unknown scenario');
  const L=positive(env.BASE_RATE,5,5), S=positive(env.SOAK_RATE,L,40);
  const stages={
    calibration:[[120,1,1,'level_1'],[30,1,2,'ramp_2'],[120,2,2,'level_2'],[30,2,5,'ramp_5'],[120,5,5,'level_5']],
    load:[[60,1,L,'ramp_up'],[60,L,L,'warmup'],[480,L,L,'measurement'],[60,L,0,'ramp_down']],
    stress:[[60,L,L,'baseline'],[30,L,2*L,'ramp_2x'],[120,2*L,2*L,'plateau_2x'],[30,2*L,4*L,'ramp_4x'],[120,4*L,4*L,'plateau_4x'],[30,4*L,8*L,'ramp_8x'],[120,8*L,8*L,'plateau_8x'],[30,8*L,L,'ramp_recovery'],[120,L,L,'recovery'],[30,L,0,'ramp_down']],
    spike:[[120,L,L,'baseline'],[5,L,8*L,'spike_up'],[60,8*L,8*L,'peak'],[5,8*L,L,'spike_down'],[180,L,L,'recovery'],[30,L,0,'ramp_down']],
    soak:[[60,1,S,'warmup'],[720,S,S,'measurement'],[30,S,L,'ramp_recovery'],[90,L,L,'recovery']],
  };
  const plan=stages[kind] || [];
  const thresholds={workflow_started:['count>0'],purchase_completion_rate:['rate>=0.99'],business_correct_rate:['rate==1'],
    http_req_failed:['rate<=0.01'],http_req_duration:['p(99)<=1500'],workflow_duration:['p(95)<=8000'],script_errors:['count==0'],dataset_errors:['count==0']};
  if (kind==='load'||kind==='calibration'||kind==='soak') thresholds.dropped_iterations=['count==0'];
  if (kind==='load'||kind==='soak') {
    thresholds['purchase_completion_rate{phase:measurement}']=['rate>=0.99'];
    thresholds['workflow_duration{phase:measurement}']=['p(95)<=8000'];
    thresholds['http_req_failed{phase:measurement}']=['rate<=0.01'];
  }
  if (kind==='smoke') thresholds.checks=['rate==1'];
  const measured=kind==='load'||kind==='soak' ? ['measurement'] : kind==='calibration' ? ['level_1','level_2','level_5'] : kind==='stress' ? ['plateau_2x','plateau_4x','plateau_8x'] : ['baseline','peak','recovery'];
  if(kind!=='smoke') for(const phase of measured) {
    thresholds[`http_req_duration{phase:${phase},operation:read}`]=['p(95)<=300'];
    thresholds[`http_req_duration{phase:${phase},operation:write}`]=['p(95)<=800'];
  }
  const [pre,max]=kind==='load' ? [64,128] : kind==='calibration' ? [32,64] : kind==='soak' ? [256,256] : [256,256];
  const scenario=kind==='smoke' ? {executor:'shared-iterations',vus:1,iterations:5,maxDuration:'2m'} : {
    executor:'ramping-arrival-rate',startRate:plan[0][1]*10,timeUnit:'10s',preAllocatedVUs:pre,maxVUs:max,
    stages:plan.map(([seconds,,to])=>({duration:`${seconds}s`,target:to*10}))};
  scenario.gracefulStop='30s';
  return {kind,plan,options:{scenarios:{[kind]:scenario},thresholds},L,S};
}
export function phaseAt(plan, seconds) {
  let elapsed=0;
  for(const [duration,,,label] of plan) { elapsed+=duration; if(seconds<elapsed) return label; }
  return plan.length ? 'drain' : 'smoke';
}
