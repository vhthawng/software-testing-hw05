// Isolated adapter test only: never targets EShop and is not homework execution evidence.
import {profile} from '../config/profiles.js';
import {makeWorkflow} from '../workflows/new-customer.js';
export {authorizeRun as setup,saveSummary as handleSummary} from '../workflows/new-customer.js';
const config=profile('smoke');
config.options.scenarios.smoke.iterations=1;
export const options=config.options;
export default makeWorkflow(config);
