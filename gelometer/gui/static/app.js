'use strict';
// Browser side of the gelometer GUI. Plain JavaScript, no framework: the page
// holds the session and asks the local server (server.py) to detect and
// calculate.
//
// The code is in js/, one file per part of the page. They are ordinary scripts
// that share their top-level names; index.html loads js/common.js first and
// this file, which starts the page, last. A function may use names from any
// file, but a statement that runs while its file loads may use only names from
// files loaded before it.

const APP_REV = '5';          // must match REV in handlers.py

busy('Starting…', async () => {
  const h = await api('/api/health');
  if (h.rev !== APP_REV) say('err', 'gelometer was updated. Reload the page to continue.');
  state.options = await api('/api/options');
  fillLadders();
  showFiles();
});
