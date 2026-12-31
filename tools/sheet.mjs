import {pathToFileURL} from "node:url";
const R="/home/claude/ev/repo/core/render/";const {launchHeadlessBrowser}=await import(R+"browser.mjs");const {startStaticServer,REPO_ROOT}=await import(R+"server.mjs");
const s=await startStaticServer({rootDir:REPO_ROOT});const b=await launchHeadlessBrowser();const p=await b.newPage({viewport:{width:1080,height:1920}});p.on("console",m=>m.type()=="error"&&console.log(m.text()));p.on("pageerror",e=>console.log("ERR",e.message));
await p.goto(s.baseUrl+"/styles/amg-sat/demo/index.html?aspect=9:16&capture=1");await p.waitForFunction(()=>window.READY===true,null,{timeout:90000});
const T=(process.argv[2]||"1.5,3.2,4.6,7.6,10,12.4,14.5,16.6,18.5").split(",");let i=0;const t0=Date.now();for(const t of T){const q=Date.now();await p.evaluate(t=>window.seekTo(t),+t);await p.screenshot({path:`/tmp/s${String(i++).padStart(2,0)}.png`});console.log(t,Date.now()-q);}
console.log("ms/frame",(Date.now()-t0)/T.length);await b.close();await s.close();process.exit(0)
