const { chromium } = require('playwright-core');
const fs = require('fs');
(async()=>{
  const { marked } = await import('marked');
  const md = fs.readFileSync('D:/SaudIA/README.md','utf8');
  const css = `body{font-family:-apple-system,Segoe UI,sans-serif;max-width:980px;margin:0 auto;padding:24px;line-height:1.5}
@media(prefers-color-scheme:dark){body{background:#0d1117;color:#e6edf3}th,td{border-color:#30363d!important}code{background:#161b22!important}}
img{max-width:100%}table{border-collapse:collapse}th,td{border:1px solid #d0d7de;padding:6px 10px}code{background:#eef;padding:1px 4px}`;
  fs.writeFileSync('readme.html', `<html><head><meta charset="utf-8"><base href="file:///D:/SaudIA/"><style>${css}</style></head><body>${marked.parse(md)}</body></html>`);
  const [,, out, scheme] = process.argv;
  const b = await chromium.launch({executablePath:'C:/Users/danie/AppData/Local/ms-playwright/chromium-1243/chrome-win64/chrome.exe'});
  const p = await b.newPage({viewport:{width:1100,height:900}, colorScheme:scheme});
  await p.goto('file:///C:/Users/danie/AppData/Local/Temp/claude/s/629719916982/scratchpad/gifs/readme.html'); await p.waitForTimeout(1200);
  const H = await p.evaluate(()=>document.body.scrollHeight);
  console.log(H);
  for (let i=0;i*1700<H;i++){ await p.screenshot({path:`${out}${i}.png`, fullPage:true, clip:{x:0,y:i*1700,width:1100,height:Math.min(1700,H-i*1700)}}); }
  await b.close();
})();
