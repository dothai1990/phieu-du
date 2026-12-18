(async()=>{const a=window.__app;a.perfReset();await new Promise(r=>setTimeout(r,4000));const d=a.perfRead();return JSON.stringify(d.spikes)+' avg '+d.avgMs+' max '+d.maxMs;})()
