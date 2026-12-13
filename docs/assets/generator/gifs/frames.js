// uso: node frames.js file.svg outdir w h fps duration [tOverride]
const { chromium } = require('playwright-core');
const fs = require('fs');
(async()=>{
  const [,, url, dir, w, h, fps, dur] = process.argv;
  fs.mkdirSync(dir,{recursive:true});
  const b = await chromium.launch({executablePath:'C:/Users/danie/AppData/Local/ms-playwright/chromium-1243/chrome-win64/chrome.exe'});
  const p = await b.newPage({viewport:{width:+w,height:+h}});
  await p.goto(url);
  const n = Math.round(+fps * +dur);
  for (let i=0;i<n;i++){
    const t = (i/ +fps)*1000;
    await p.evaluate((t)=>{ document.getAnimations().forEach(a=>{a.pause(); a.currentTime=t;}); }, t);
    await p.screenshot({path:`${dir}/f${String(i).padStart(4,'0')}.png`});
  }
  await b.close();
})();
