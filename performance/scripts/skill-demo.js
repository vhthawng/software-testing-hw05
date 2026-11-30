// Recording aid only: separate from the submitted formal scenario profiles.
import {profile} from '../config/profiles.js';
import {makeWorkflow} from '../workflows/new-customer.js';
export {authorizeRun as setup, saveSummary as handleSummary} from '../workflows/new-customer.js';

const config = profile('load', __ENV);
// Reuse validated load.csv allocation and the complete purchase assertions.
config.plan = [[30, 1, 1, 'warmup'], [90, 1, 1, 'measurement']];
config.options.scenarios = {
  skill_demo: {
    executor: 'constant-arrival-rate', rate: 1, timeUnit: '1s',
    duration: '120s', preAllocatedVUs: 8, maxVUs: 16, gracefulStop: '30s',
  },
};
export const options = config.options;
export default makeWorkflow(config);
