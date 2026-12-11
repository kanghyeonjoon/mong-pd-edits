// Premiere bridge client with a configurable timeout.
// Usage:
//   node pp.cjs ping
//   node pp.cjs action <name> '<params-json>'
//   node pp.cjs jsx <file.jsx> [timeoutSec]      -> runs the file's code via runExtendScript
//   node pp.cjs eval '<code>' [timeoutSec]
// The JSX code should end with an expression; JSON.stringify it yourself if needed.
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const BRIDGE = process.env.PREMIERE_BRIDGE || path.join(os.homedir(), 'premiere-bridge');  // the CEP bridge checkout (its cep-panel holds node_modules/ws)
const WebSocket = require(path.join(BRIDGE, 'upstream/cep-panel/node_modules/ws'));

function call(action, params = {}, timeoutSec = 120) {
  const token = fs.readFileSync(path.join(os.homedir(), '.premierpro-mcp/cep-token'), 'utf8').trim();
  return new Promise((resolve, reject) => {
    const ws = new WebSocket('ws://127.0.0.1:9801', { headers: { Authorization: 'Bearer ' + token } });
    const requestId = crypto.randomUUID();
    const timer = setTimeout(() => { ws.terminate(); reject(new Error('timeout after ' + timeoutSec + 's')); }, timeoutSec * 1000);
    const finish = (err, val) => { clearTimeout(timer); try { ws.close(); } catch (e) {} err ? reject(err) : resolve(val); };
    ws.on('error', (e) => finish(e));
    ws.on('unexpected-response', (req, res) => finish(new Error('HTTP ' + res.statusCode)));
    ws.on('open', () => ws.send(JSON.stringify({ action, params, requestId })));
    ws.on('message', (data) => { const v = JSON.parse(data); if (v.requestId === requestId) finish(null, v); });
  });
}

async function main() {
  const [mode, a, b, c] = process.argv.slice(2);
  let res;
  if (mode === 'ping') res = await call('ping', {}, Number(a) || 120);
  else if (mode === 'action') res = await call(a, b ? JSON.parse(b) : {}, Number(c) || 120);
  else if (mode === 'jsx' || mode === 'eval') {
    const code = mode === 'jsx' ? fs.readFileSync(a, 'utf8') : a;
    res = await call('evalCommand', { function_name: 'runExtendScript', args_json: JSON.stringify({ script: code }) }, Number(b) || 300);
  } else throw new Error('unknown mode');
  process.stdout.write(JSON.stringify(res, null, 1) + '\n');
  if (!res.success) process.exitCode = 1;
}
main().catch((e) => { console.error('ERR', e.message); process.exitCode = 2; });
