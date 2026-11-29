import {profile} from '../config/profiles.js';
import {makeWorkflow} from '../workflows/new-customer.js';
export {authorizeRun as setup, saveSummary as handleSummary} from '../workflows/new-customer.js';
const config=profile('calibration',__ENV);
export const options=config.options;
export default makeWorkflow(config);
