// Copy into the target project and adapt assertions to its API contract.
// This GET smoke test has no default latency SLO and is not a business workflow.
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate } from 'k6/metrics';

function numberEnv(name, fallback, minimum, maximum, integer = false) {
  const raw = __ENV[name];
  const value = raw === undefined ? fallback : Number(raw);
  if (raw === '' || !Number.isFinite(value) || value < minimum ||
      value > maximum || (integer && !Number.isInteger(value))) {
    throw new Error(`Invalid ${name}`);
  }
  return value;
}

const target = __ENV.TARGET_URL;
if (!target || !/^https?:\/\//i.test(target)) {
  throw new Error('Set TARGET_URL to the explicitly selected HTTP(S) endpoint');
}
const expectedStatus = numberEnv('EXPECTED_STATUS', 200, 100, 599, true);
const pauseSeconds = numberEnv('PAUSE_SECONDS', 1, 0, Infinity);
const operationOk = new Rate('operation_ok');
const thresholds = {
  http_reqs: ['count>0'],
  http_req_failed: ['rate==0'],
  checks: ['rate==1'],
  operation_ok: ['rate==1'],
};
if (__ENV.P95_MS !== undefined) {
  thresholds.http_req_duration = [
    `p(95)<${numberEnv('P95_MS', undefined, Number.MIN_VALUE, Infinity)}`,
  ];
}

export const options = {
  scenarios: {
    smoke: {
      executor: 'constant-vus',
      vus: numberEnv('VUS', 1, 1, Number.MAX_SAFE_INTEGER, true),
      duration: __ENV.DURATION || '10s',
      gracefulStop: '5s',
    },
  },
  thresholds,
};

// HTTP failure accounting follows the selected contract; checks also verify body.
http.setResponseCallback(http.expectedStatuses(expectedStatus));

export default function () {
  const response = http.get(target, {
    timeout: __ENV.REQUEST_TIMEOUT || '5s',
    redirects: 0,
    tags: { name: 'smoke_endpoint', operation: 'read' },
  });
  const conditions = {
    'expected status': (r) => r.status === expectedStatus,
  };
  if (__ENV.EXPECTED_BODY_TEXT !== undefined) {
    conditions['expected body content'] = (r) =>
      typeof r.body === 'string' && r.body.includes(__ENV.EXPECTED_BODY_TEXT);
  }
  const ok = check(response, conditions);
  // Exactly one business-success sample for this one-operation iteration.
  operationOk.add(ok);
  sleep(pauseSeconds);
}
