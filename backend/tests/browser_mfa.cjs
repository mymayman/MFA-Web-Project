// Real Flask + installed Chrome. Every account, key and database is disposable.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {spawn, spawnSync} = require('node:child_process');
const {randomBytes} = require('node:crypto');
const assert = require('node:assert/strict');

const project = process.cwd();
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'mpay-mfa-qa-'));
fs.mkdirSync(path.join(temp, 'keys'));
fs.mkdirSync(path.join(temp, 'database'));
const database = path.join(temp, 'database', 'browser-mfa.sqlite3');
const keyFile = path.join(temp, 'keys', 'totp.key');
fs.writeFileSync(keyFile, randomBytes(32), {flag:'wx',mode:0o600});
const python = path.join(project, 'backend/.venv/Scripts/python.exe');
const env = {...process.env, MPAY_TOTP_KEY_FILE:keyFile};
const pythonCode = `
import json,sys,time,threading
from app import create_app
from werkzeug.serving import make_server
clock={'now':int(time.time())}
app=create_app({'DATABASE':sys.argv[1],'TIME_PROVIDER':lambda:clock['now']})
server=make_server('127.0.0.1',0,app,threaded=True)
threading.Thread(target=server.serve_forever,daemon=True).start()
print('READY='+json.dumps({'port':server.server_port,'now':clock['now']}),flush=True)
for line in sys.stdin:
    command=json.loads(line)
    clock['now']+=command['advance']
    print('CLOCK='+str(clock['now']),flush=True)
`;
let chrome,server,session,seq=0,buffer='',clock,serverText='';
const pending=new Map(),errors=[],requests=[];
const pause=ms=>new Promise(resolve=>setTimeout(resolve,ms));
function send(method,params={},sessionId){
  return new Promise((resolve,reject)=>{
    const id=++seq,timer=setTimeout(()=>{pending.delete(id);reject(new Error('CDP timeout: '+method));},15000);
    pending.set(id,{resolve,reject,timer});
    chrome.stdio[3].write(JSON.stringify({id,method,params,...(sessionId?{sessionId}:{})})+'\0');
  });
}
function receive(chunk){
  buffer+=chunk;let end;
  while((end=buffer.indexOf('\0'))!==-1){
    const message=JSON.parse(buffer.slice(0,end));buffer=buffer.slice(end+1);
    if(message.id&&pending.has(message.id)){
      const item=pending.get(message.id);clearTimeout(item.timer);pending.delete(message.id);
      message.error?item.reject(new Error('CDP command failed')):item.resolve(message.result);
    }
    if(message.method==='Runtime.exceptionThrown') errors.push(message.params.exceptionDetails);
    if(message.method==='Network.requestWillBeSent') requests.push(message.params.request.url);
  }
}
async function run(expression){
  const result=await send('Runtime.evaluate',{expression,returnByValue:true,awaitPromise:true,userGesture:true},session);
  if(result.exceptionDetails)throw new Error('Browser script execution failed');
  return result.result.value;
}
async function waitFor(expression){
  for(let i=0;i<140;i++){if(await run(expression))return;await pause(50);}
  throw new Error('UI timeout: '+expression);
}
async function route(hash,selector){
  await run(`location.hash=${JSON.stringify(hash)}`);await pause(150);
  if(selector)await waitFor(`!!document.querySelector(${JSON.stringify(selector)})`);
}
async function checkResponsive(selector){
  for(const width of [320,390,768,1440]){
    await send('Emulation.setDeviceMetricsOverride',{width,height:900,deviceScaleFactor:1,mobile:width<600},session);
    await pause(50);
    assert.equal(await run('document.documentElement.scrollWidth>innerWidth'),false,'Page must fit viewport');
    assert.equal(await run(`Array.from(document.querySelectorAll(${JSON.stringify(selector)})).every(element=>{const box=element.getBoundingClientRect();return box.left>=-1&&box.right<=innerWidth+1&&element.scrollWidth<=element.clientWidth+1})`),true,'MFA content must fit viewport');
  }
}
async function advance(seconds=30){
  const expected=clock+seconds;server.stdin.write(JSON.stringify({advance:seconds})+'\n');
  for(let i=0;i<100;i++){if(serverText.includes('CLOCK='+expected)){clock=expected;return;}await pause(20);}
  throw new Error('Test clock timeout');
}
function otp(){
  // Captured pipe output is private IPC, never printed or written to artifacts.
  const helper=`import sys,sqlite3,pyotp;from app import create_app;from app.totp_crypto import decrypt_secret;app=create_app({'DATABASE':sys.argv[1]});ctx=app.app_context();ctx.push();c=sqlite3.connect(sys.argv[1]);r=c.execute('SELECT user_id,ciphertext FROM user_totp UNION ALL SELECT user_id,ciphertext FROM totp_enrollments LIMIT 1').fetchone();print(pyotp.TOTP(decrypt_secret(r[0],r[1])).at(int(sys.argv[2])),end='')`;
  const result=spawnSync(python,['-B','-c',helper,database,String(clock)],{cwd:path.join(project,'backend'),env,windowsHide:true,encoding:'utf8'});
  if(result.status!==0||!/^\d{6}$/.test(result.stdout))throw new Error('Unable to generate isolated test OTP');
  return result.stdout;
}
async function fill(selector,value){
  await run(`document.querySelector(${JSON.stringify(selector)}).value=${JSON.stringify(value)};document.querySelector(${JSON.stringify(selector)}).dispatchEvent(new Event('input',{bubbles:true}))`);
}
async function submit(selector){await run(`document.querySelector(${JSON.stringify(selector)}).requestSubmit()`);}

(async()=>{
  try{
    server=spawn(python,['-u','-B','-c',pythonCode,database],{cwd:path.join(project,'backend'),env,stdio:['pipe','pipe','pipe'],windowsHide:true});
    const ready=await new Promise((resolve,reject)=>{
      const timer=setTimeout(()=>reject(new Error('Flask startup timeout')),15000);
      server.stdout.on('data',chunk=>{serverText+=chunk;const match=serverText.match(/READY=(\{[^\n]+\})/);if(match){clearTimeout(timer);resolve(JSON.parse(match[1]));}});
      server.on('error',reject);server.on('exit',code=>{if(code)reject(new Error('Isolated Flask failed to start'));});
    });
    clock=ready.now;const base=`http://127.0.0.1:${ready.port}/`;
    chrome=spawn(process.env.MPAY_CHROME_PATH||'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',['--headless=new','--remote-debugging-pipe','--no-first-run','--no-default-browser-check','--disable-extensions','--disable-background-networking','--disable-sync','--user-data-dir='+path.join(temp,'profile')],{stdio:['ignore','ignore','pipe','pipe','pipe'],windowsHide:true});
    chrome.stdio[4].setEncoding('utf8');chrome.stdio[4].on('data',receive);
    await send('Browser.getVersion');
    const target=await send('Target.createTarget',{url:'about:blank'});
    session=(await send('Target.attachToTarget',{targetId:target.targetId,flatten:true})).sessionId;
    await send('Runtime.enable',{},session);await send('Page.enable',{},session);await send('Network.enable',{},session);
    await send('Emulation.setDeviceMetricsOverride',{width:1440,height:1000,deviceScaleFactor:1,mobile:false},session);
    await send('Page.navigate',{url:base+'#register'},session);
    await waitFor('!!document.querySelector("#fullname")');
    await fill('#fullname','MFA Research');await fill('#email','mfa-browser@example.test');
    await fill('#password','Research-only-password-2026!');await fill('#confirm-password','Research-only-password-2026!');
    await run('document.querySelector("[type=checkbox]").checked=true');await submit('#auth-form');
    await waitFor('location.hash==="#login"');
    await waitFor('document.querySelector("#auth-form")?.dataset.mode==="login"');
    await fill('#email','mfa-browser@example.test');await fill('#password','Research-only-password-2026!');await submit('#auth-form');
    await waitFor('!!document.querySelector(".wallet-card")');
    await route('security','#mfa-status');
    assert.ok(await run('document.querySelector("#mfa-status").textContent.includes("Chưa bật")'));
    await run('document.querySelector("[data-action=mfa-setup]").click()');
    await waitFor('!!document.querySelector("#mfa-setup-form")');
    await fill('#mfa-password','Wrong-password-1!');await submit('#mfa-setup-form');
    await waitFor('document.querySelector("#mfa-setup-form .form-error").textContent.length>0');
    await fill('#mfa-password','Research-only-password-2026!');await submit('#mfa-setup-form');
    await waitFor('!!document.querySelector(".mfa-enrollment-qr")');
    assert.ok(await run('document.querySelector(".mfa-enrollment-qr").src.startsWith("data:image/svg+xml;base64,")'));
    await checkResponsive('dialog[open],.mfa-enrollment-qr,#enrollment-otp');
    await fill('#enrollment-otp',otp());await submit('#mfa-confirm-form');
    await waitFor('document.querySelector("#mfa-status").textContent.includes("Đã bật")');
    assert.equal(await run('!!document.querySelector(".mfa-enrollment-qr")'),false);
    console.log('PASS password reauthentication, enrollment QR, confirmation and real status');
    await send('Page.reload',{},session);await waitFor('!!document.querySelector("#mfa-status")');
    assert.ok(await run('document.querySelector("#mfa-status").textContent.includes("Đã bật")'));
    await run('document.querySelector("[data-action=reset]").click()');
    await run('document.querySelector("[data-action=confirm-reset]").click()');await pause(200);
    assert.ok(await run('document.querySelector("#mfa-status").textContent.includes("Đã bật")'));
    await run('document.querySelector(".profile-card [data-action=logout]").click()');
    await waitFor('location.hash==="#login"');
    await waitFor('document.querySelector("#auth-form")?.dataset.mode==="login"');await advance();
    await fill('#email','mfa-browser@example.test');await fill('#password','Research-only-password-2026!');await submit('#auth-form');
    await waitFor('!!document.querySelector("#mfa-login-form")');
    assert.equal(await run('fetch("/api/auth/me").then(r=>r.status)'),401);
    assert.equal(await run('fetch("/api/dashboard").then(r=>r.status)'),401);
    for(const protectedRoute of ['dashboard','history','security']){
      await route(protectedRoute,'#mfa-login-form');
      assert.equal(await run('location.hash'),'#otp');
      assert.equal(await run('!!document.querySelector(".wallet-card,.profile-card,#transaction-list")'),false);
    }
    await send('Page.reload',{},session);await waitFor('!!document.querySelector("#mfa-login-form")');
    await checkResponsive('#mfa-login-form,#login-otp');
    await fill('#login-otp','99999');await submit('#mfa-login-form');
    assert.equal(await run('!!document.querySelector(".wallet-card")'),false);
    const code=otp();
    await fill('#login-otp',code==='000000'?'000001':'000000');await submit('#mfa-login-form');
    await waitFor('document.querySelector("#mfa-login-form .form-error").textContent.length>0');
    await fill('#login-otp',otp());await submit('#mfa-login-form');
    await waitFor('!!document.querySelector(".wallet-card")');
    console.log('PASS pending MFA blocks protected APIs; reload resumes OTP; correct OTP opens dashboard');
    for(const [hash,selector] of [['transfer','#transfer-form'],['history','#transaction-list'],['security','#mfa-status'],['dashboard','.wallet-card']]){
      await route(hash,selector);
      assert.equal(await run('document.documentElement.scrollWidth>innerWidth'),false);
    }
    const startingBalance=await run('Number(document.querySelector(".balance").textContent.replace(/\\D/g,""))');
    await run('document.querySelector(".wallet-actions [data-action=topup]").click()');
    await fill('#topup-amount','100000');await submit('#topup-form');
    await waitFor(`Number(document.querySelector('.balance')?.textContent.replace(/\\D/g,''))===${startingBalance+100000}`);
    await route('transfer','#transfer-form');
    await run('document.querySelector("#recipient").selectedIndex=1');
    await fill('#amount','25000');await fill('#note','MFA wallet regression');await submit('#transfer-form');
    await waitFor('!!document.querySelector("#confirm-transfer")');await submit('#confirm-transfer');
    await waitFor('location.hash==="#history"&&!!document.querySelector("#history-filter")');
    await run('document.querySelector("#history-filter").value="topup";document.querySelector("#history-filter").dispatchEvent(new Event("change",{bubbles:true}))');
    assert.ok(await run('document.querySelectorAll("#transaction-list .transaction-row").length>0'));
    assert.ok(await run('Array.from(document.querySelectorAll("#transaction-list .transaction-amount")).every(element=>element.classList.contains("income"))'));
    await run('document.querySelector("#history-filter").value="transfer";document.querySelector("#history-filter").dispatchEvent(new Event("change",{bubbles:true}))');
    await fill('#history-search','MFA wallet regression');
    assert.equal(await run('document.querySelectorAll("#transaction-list .transaction-row").length'),1);
    await run('document.querySelector("#transaction-list [data-action=detail]").click()');
    assert.ok(await run('document.querySelector(".detail-list").textContent.includes("MFA wallet regression")'));
    await run('document.querySelector("[data-action=close-modal]").click()');
    // Inspect the generated demo CSV in memory; avoid writing a download file.
    await run('window.mpayOriginalURL=URL.createObjectURL;window.mpayCSV=null;URL.createObjectURL=blob=>{blob.text().then(text=>{window.mpayCSV=text});return window.mpayOriginalURL(blob)};window.mpayPreventDownload=event=>{if(event.target.closest("a[download]"))event.preventDefault()};document.addEventListener("click",window.mpayPreventDownload,true);document.querySelector("[data-action=export]").click()');
    await waitFor('typeof window.mpayCSV==="string"');
    assert.ok(await run('window.mpayCSV.includes("MFA wallet regression")&&window.mpayCSV.includes("25000")&&window.mpayCSV.includes("transfer")'));
    assert.equal(await run('window.mpayCSV.split("\\r\\n").length'),2);
    await run('URL.createObjectURL=window.mpayOriginalURL;document.removeEventListener("click",window.mpayPreventDownload,true);delete window.mpayOriginalURL;delete window.mpayPreventDownload;delete window.mpayCSV');
    await route('dashboard','.wallet-card');
    assert.equal(await run('Number(document.querySelector(".balance").textContent.replace(/\\D/g,""))'),startingBalance+75000);
    console.log('PASS wallet top-up/transfer balances, history type/search/detail and filtered CSV export');
    await run('document.querySelector("[data-action=receive]").click()');
    assert.equal(await run('document.querySelector(".receive-content h3").textContent'),'MFA Research');
    await run('document.querySelector("[data-action=close-modal]").click()');
    await route('security','#mfa-status');await advance();
    await run('document.querySelector("[data-action=mfa-disable]").click()');
    await waitFor('!!document.querySelector("#mfa-disable-form")');
    await fill('#mfa-password','Research-only-password-2026!');await fill('#disable-otp',otp());await submit('#mfa-disable-form');
    await waitFor('document.querySelector("#mfa-status").textContent.includes("Chưa bật")');
    assert.equal(await run('Object.keys(localStorage).length+Object.keys(sessionStorage).length'),0);
    assert.equal(await run('location.search'), '');
    await checkResponsive('#mfa-status');
    assert.equal(errors.length,0,'No unhandled browser errors');
    assert.equal(requests.some(url=>url.startsWith('http')&&!url.startsWith(base)),false,'No external QR or OTP service');
    console.log('PASS MFA state survives reload/demo reset; wallet screens/QR retained; disable requires factors; enrollment QR/OTP/security responsive 320–1440px; no web storage/external requests');
    console.log('Browser MFA regression passed. Physical Authenticator apps were not tested.');
  }finally{
    if(chrome){try{await send('Browser.close');}catch{}chrome.kill();}
    if(server)server.kill();
  }
})().catch(error=>{console.error(error.stack);process.exitCode=1;});
