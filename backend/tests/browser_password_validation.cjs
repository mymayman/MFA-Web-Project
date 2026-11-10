const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { randomBytes } = require('node:crypto');
const assert = require('node:assert/strict');
// Run from the repository root; all accounts and SQLite files are temporary.
const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'mpay-auth-qa-'));
fs.mkdirSync(path.join(temp, 'keys'));
fs.mkdirSync(path.join(temp, 'database'));
const keyFile = path.join(temp, 'keys', 'totp.key');
fs.writeFileSync(keyFile, randomBytes(32), {flag: 'wx', mode: 0o600});
const project = process.cwd();
const pythonCode = "import sys;from app import create_app;from werkzeug.serving import make_server;app=create_app({'DATABASE':sys.argv[1]});server=make_server('127.0.0.1',0,app,threaded=True);print('PORT='+str(server.server_port),flush=True);server.serve_forever()";
let chrome, server, session, seq = 0, buffer = '';
const pending = new Map(), errors = [], requests = [];
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
function send(method, params = {}, sessionId) {
  return new Promise((resolve, reject) => {
    const id = ++seq;
    const timer = setTimeout(() => { pending.delete(id); reject(new Error('CDP timeout: ' + method)); }, 15000);
    pending.set(id, { resolve, reject, timer });
    chrome.stdio[3].write(JSON.stringify({ id, method, params, ...(sessionId ? { sessionId } : {}) }) + '\0');
  });
}
function receive(chunk) {
  buffer += chunk;
  let end;
  while ((end = buffer.indexOf('\0')) !== -1) {
    const message = JSON.parse(buffer.slice(0, end)); buffer = buffer.slice(end + 1);
    if (message.id && pending.has(message.id)) { const item = pending.get(message.id); clearTimeout(item.timer); pending.delete(message.id); message.error ? item.reject(new Error(JSON.stringify(message.error))) : item.resolve(message.result); }
    if (message.method === 'Runtime.exceptionThrown') errors.push(message.params.exceptionDetails);
    if (message.method === 'Network.requestWillBeSent') requests.push(message.params.request.url);
  }
}
async function run(expression) {
  const result = await send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true, userGesture: true }, session);
  if (result.exceptionDetails) throw new Error('Browser script execution failed');
  return result.result.value;
}
async function waitFor(expression) {
  for (let i = 0; i < 100; i++) { if (await run(expression)) return; await pause(50); }
  throw new Error('UI timeout: ' + expression);
}
async function route(hash, selector) { await run(`location.hash=${JSON.stringify(hash)}`); await pause(150); if (selector) await waitFor(`!!document.querySelector(${JSON.stringify(selector)})`); }
(async () => {
 try {
  server = spawn(path.join(project, 'backend/.venv/Scripts/python.exe'), ['-u', '-c', pythonCode, path.join(temp, 'database', 'browser-test.sqlite3')], { cwd: path.join(project, 'backend'), env: {...process.env, MPAY_TOTP_KEY_FILE: keyFile}, stdio: ['ignore','pipe','pipe'], windowsHide: true });
  const port = await new Promise((resolve, reject) => {
    let output = '';
    const timer = setTimeout(() => reject(new Error('Flask startup timeout')), 15000);
    server.stdout.on('data', chunk => { output += chunk; const match = output.match(/PORT=(\d+)/); if (match) { clearTimeout(timer); resolve(Number(match[1])); } });
    server.on('error', reject);
  });
  const url = `http://127.0.0.1:${port}/`;
  chrome = spawn(process.env.MPAY_CHROME_PATH || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe', ['--headless=new','--remote-debugging-pipe','--no-first-run','--no-default-browser-check','--disable-extensions','--disable-background-networking','--disable-sync','--user-data-dir=' + path.join(temp, 'profile')], { stdio: ['ignore','ignore','pipe','pipe','pipe'], windowsHide: true });
  chrome.stdio[4].setEncoding('utf8'); chrome.stdio[4].on('data', receive);
  await send('Browser.getVersion');
  const target = await send('Target.createTarget', { url: 'about:blank' });
  session = (await send('Target.attachToTarget', { targetId: target.targetId, flatten: true })).sessionId;
  await send('Runtime.enable', {}, session); await send('Page.enable', {}, session); await send('Network.enable', {}, session);
  await send('Emulation.setDeviceMetricsOverride', { width: 1440, height: 1000, deviceScaleFactor: 1, mobile: false }, session);
  await send('Page.navigate', { url: url + '#register' }, session);
  await waitFor('!!document.querySelector("#fullname")');
  await run(`document.querySelector('#fullname').value='Validation Research';document.querySelector('#email').value='validation@example.test';document.querySelector('#password').value='A1!'+'p'.repeat(11);document.querySelector('#confirm-password').value='A1!'+'p'.repeat(12);document.querySelector('[type=checkbox]').checked=true;document.querySelector('#auth-form').requestSubmit()`);
  await waitFor('document.querySelector("#auth-error").textContent.length > 0');
  await run(`document.querySelector('#confirm-password').value='A1!'+'p'.repeat(11);document.querySelector('#confirm-password').dispatchEvent(new Event('input',{bubbles:true}))`);
  const staleError = await run('document.querySelector("#auth-error").textContent.length > 0');
  const attributes = await run(`({min:document.querySelector('#password').getAttribute('minlength'),max:document.querySelector('#password').getAttribute('maxlength'),pattern:document.querySelector('#password').getAttribute('pattern'),required:document.querySelector('#password').required})`);
  await route('login'); await route('register', '#fullname');
  await run('document.querySelector("#password").focus()');
  await send('Input.insertText', { text: String.fromCodePoint(0x1f512).repeat(128) }, session);
  const preservedCount = await run('Array.from(document.querySelector("#password").value).length');
  console.log(JSON.stringify({stale_error_after_correction:staleError,unicode_128_preserved_codepoints:preservedCount,password_attributes:attributes}));
  if (process.argv.includes('--baseline')) return;
  assert.equal(staleError, false, 'Old mismatch error must clear on correction');
  assert.equal(preservedCount, 128, 'Native UTF-16 maxlength must not truncate a valid Unicode password');
  assert.equal(attributes.min, '7'); assert.equal(attributes.max, null); assert.equal(attributes.pattern, null); assert.equal(attributes.required, true);
  for (const routeName of ['login','register']) {
    await route(routeName);
    assert.equal(await run('document.querySelectorAll("#phone,input[type=tel]").length'),0);
    assert.equal(await run('document.querySelectorAll(".auth-switch a").length'),1);
    assert.equal(await run('document.querySelectorAll(".auth-form-wrap > a.button.secondary").length'),0);
  }
  console.log('PASS no phone field and only the bottom login/register switch remains');
  const cases = [[6,false],[7,true],[14,true],[15,true],[128,true],[129,false]];
  let sample = 0;
  for (const [length, accepted] of cases) {
    await route('login'); await route('register', '#fullname');
    await run(`document.querySelector('#fullname').value='Validation Research';document.querySelector('#email').value='sample${++sample}@example.test';document.querySelector('[type=checkbox]').checked=true`);
    for (const selector of ['#password','#confirm-password']) {
      await run(`document.querySelector(${JSON.stringify(selector)}).focus()`); await send('Input.insertText', { text: 'A1!'+'p'.repeat(length-3) }, session);
    }
    assert.ok(await run(`document.querySelector('#password').value === ('A1!'+'p'.repeat(${length}-3))`), 'Input must preserve the entire password');
    const before = requests.filter(address => address.endsWith('/api/auth/register')).length;
    await run('document.querySelector("#auth-form").requestSubmit()');
    if (accepted) await waitFor('location.hash === "#login"');
    else {
      await waitFor('document.querySelector("#auth-error").textContent.length > 0');
      assert.equal(requests.filter(address => address.endsWith('/api/auth/register')).length, before, 'Invalid input must not reach registration API');
    }
  }
  console.log('PASS ASCII 6/7/14/15/128/129 boundaries and no silent truncation');
  for (const length of [7,128,129]) {
    await route('login'); await route('register', '#fullname');
    await run(`document.querySelector('#fullname').value='Validation Research';document.querySelector('#email').value='unicode${length}@example.test';document.querySelector('[type=checkbox]').checked=true`);
    for (const selector of ['#password','#confirm-password']) {
      await run(`document.querySelector(${JSON.stringify(selector)}).focus()`); await send('Input.insertText', { text: 'A1!'+String.fromCodePoint(0x1f512).repeat(length-3) }, session);
    }
    assert.equal(await run('Array.from(document.querySelector("#password").value).length'), length);
    await run('document.querySelector("#auth-form").requestSubmit()');
    if (length <= 128) await waitFor('location.hash === "#login"');
    else await waitFor('document.querySelector("#auth-error").textContent.length > 0');
  }
  console.log('PASS Unicode codepoint length agrees with Flask and full pasted value is preserved');
  await route('login'); await route('register', '#fullname');
  await run(`document.querySelector('#fullname').value='Validation Research';document.querySelector('#email').value='exact@example.test';document.querySelector('[type=checkbox]').checked=true;document.querySelector('#password').value='A1!'+'\u1ead'.repeat(7);document.querySelector('#confirm-password').value=('A1!'+'\u1ead'.repeat(7)).normalize('NFD');document.querySelector('#auth-form').requestSubmit()`);
  await waitFor('document.querySelector("#auth-error").textContent.length > 0');
  await run(`document.querySelector('#confirm-password').value='A1!'+'\u1ead'.repeat(7);document.querySelector('#confirm-password').dispatchEvent(new Event('input',{bubbles:true}))`);
  assert.equal(await run('document.querySelector("#auth-error").textContent'), '');
  // Simulate the reported stale API error without running an obsolete backend.
  await run(`window.savedRegister=window.MPAY_AUTH.register;window.MPAY_AUTH.register=async()=>{throw new Error('Old API validation error')};document.querySelector('#auth-form').requestSubmit()`);
  await waitFor('document.querySelector("#auth-error").textContent === "Old API validation error"');
  await run(`window.MPAY_AUTH.register=window.savedRegister;delete window.savedRegister;document.querySelector('#password').value='A1!'+'\u1ead'.repeat(7);document.querySelector('#confirm-password').value='A1!'+'\u1ead'.repeat(7);document.querySelector('#password').dispatchEvent(new Event('input',{bubbles:true}))`);
  assert.equal(await run('document.querySelector("#auth-error").textContent'), '');
  await run('document.querySelector("#auth-form").requestSubmit()');
  await waitFor('location.hash === "#login"');
  assert.equal(errors.length, 0, 'No unhandled browser errors');
  console.log('PASS exact Unicode confirmation and clearing both mismatch and API errors on editing');
  for (const fixture of ['abcdefg','Abcdef!','abc123!','Abcd123','Abc123 ']) {
    await route('register', '#fullname');
    await run(`document.querySelector('#fullname').value='Validation Research';document.querySelector('#email').value='weak@example.test';document.querySelector('#password').value=${JSON.stringify(fixture)};document.querySelector('#confirm-password').value=${JSON.stringify(fixture)};document.querySelector('[type=checkbox]').checked=true;document.querySelector('#auth-form').requestSubmit()`);
    await waitFor('document.querySelector("#auth-error").textContent.length>0');
    assert.ok(await run('document.querySelector("#auth-error").textContent.includes("(0–9)")'));
    await route('login');
  }
  console.log('PASS missing uppercase/digit/special is rejected in the UI');
  await route('register', '#fullname');
  await run(`document.querySelector('#fullname').value='Validation Research';document.querySelector('#email').value='exact@example.test';document.querySelector('#password').value='Research1!';document.querySelector('#confirm-password').value='Research1!';document.querySelector('[type=checkbox]').checked=true;document.querySelector('#auth-form').requestSubmit()`);
  await waitFor('document.querySelector("#auth-error").textContent.length>0');
  assert.ok(await run('document.querySelector("#auth-error").textContent.startsWith("Email ")'));
  await route('login');
  console.log('PASS duplicate email shows registration error');
  await run(`document.querySelector('#email').value='exact@example.test';document.querySelector('#password').value='A1!'+'\u1ead'.repeat(7);document.querySelector('#auth-form').requestSubmit()`);
  await waitFor('!!document.querySelector(".wallet-card")');
  const accountName = await run('fetch("/api/auth/me").then(r=>r.json()).then(p=>p.user.display_name)');
  for (const action of ['receive','qr']) {
    await run(`document.querySelector('[data-action="${action}"]').click()`);
    assert.equal(await run('document.querySelector(".receive-content h3").textContent'), accountName);
    assert.equal(await run('document.querySelector(".receive-content .avatar").textContent'), 'VR');
    await run('document.querySelector("[data-action=close-modal]").click()');
  }
  await send('Page.reload', {}, session);
  await waitFor('!!document.querySelector(".wallet-card")');
  await run('document.querySelector("[data-action=qr]").click()');
  assert.equal(await run('document.querySelector(".receive-content h3").textContent'), accountName);
  await run('document.querySelector("[data-action=close-modal]").click()');
  console.log('PASS receive/QR owner name and avatar follow the registered account, including reload');
  await route('security','.profile-card');
  assert.equal(await run('fetch("/api/auth/me").then(r=>r.json()).then(p=>Object.hasOwn(p.user,"phone"))'), false);
  await run('document.querySelector(".profile-card [data-action=logout]").click()');
  await waitFor('location.hash==="#login"');
  console.log('PASS strong-password login, profile and logout');
  console.log('Browser password validation regression passed.');
 } finally {
  if (chrome) { try { await send('Browser.close'); } catch {} chrome.kill(); }
  if (server) server.kill();
 }
})().catch(error => { console.error(error.stack); process.exitCode = 1; });
