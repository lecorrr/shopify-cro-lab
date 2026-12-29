// Prints the hits that the pixel makes of the pages it is given. For the tests of the shoppers.

import { text } from 'node:stream/consumers';
import { openPage } from './page.js';

const hits = [];
for (const { events, ...where } of JSON.parse(await text(process.stdin))) {
  const page = openPage(where);
  await page.publish(...events);
  hits.push(...page.batches.flat());
}
process.stdout.write(JSON.stringify(hits));
