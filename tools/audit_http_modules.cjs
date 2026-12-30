#!/usr/bin/env node
'use strict';

// Offline matching and replay against decode_http_jsonl.py output. No network calls.
const fs = require('fs');
const path = require('path');
const vm = require('vm');

const args = process.argv.slice(2);
if (!args[0] || args[0].startsWith('--')) {
  process.stderr.write('Usage: node tools/audit_http_modules.cjs SESSION/decoded/index.jsonl [--output FILE] [--app NAME]\n');
  process.exit(2);
}
const input = path.resolve(args.shift());
let output = path.join(path.dirname(input), 'module-audit.json');
const selected = [];
while (args.length) {
  const option = args.shift();
  if (option === '--output' && args.length) output = path.resolve(args.shift());
  else if (option === '--app' && args.length) selected.push(args.shift());
  else throw new Error('Unknown or incomplete option: ' + option);
}
const root = path.resolve(__dirname, '..');
const decoded = path.dirname(input);
const apps = selected.length ? selected : ['huya', 'zhihu', 'iqiyi', 'reddit', 'youtube', 'qqmusic'];
const modules = [];
const sourceCache = new Map();

function localSource(url) {
  let relative = new URL(url).pathname;
  if (relative.includes('/main/')) relative = relative.split('/main/').slice(1).join('/main/');
  else relative = relative.replace(/^\//, '');
  const file = path.resolve(root, relative);
  if (!file.startsWith(root + path.sep)) throw new Error('Script is outside the repository');
  if (!sourceCache.has(file)) sourceCache.set(file, fs.readFileSync(file, 'utf8'));
  return sourceCache.get(file);
}

for (const app of apps) {
  if (!/^[a-z0-9_-]+$/.test(app)) throw new Error('Invalid app name');
  const file = path.join(root, app, app + '-adblock.sgmodule');
  const source = fs.readFileSync(file, 'utf8');
  const module = {app, file: path.relative(root, file), domains: [], rewrites: [], hooks: []};
  let section = '';
  for (const raw of source.split('\n')) {
    const line = raw.trim();
    if (line.startsWith('[')) { section = line.slice(1, -1); continue; }
    if (section === 'Rule' && /^DOMAIN(?:-SUFFIX)?,/.test(line)) {
      const [kind, host, action] = line.split(',').map(x => x.trim());
      if (action === 'REJECT') module.domains.push({kind, host});
    }
    if (section === 'URL Rewrite' && line.startsWith('^')) {
      const split = line.lastIndexOf(' - ');
      if (split >= 0 && /^reject(?:-|$)/.test(line.slice(split + 3))) {
        module.rewrites.push({pattern: new RegExp(line.slice(0, split)), action: line.slice(split + 3)});
      }
    }
    if (section === 'Script' && /type=http-(?:request|response)/.test(line)) {
      const pattern = line.match(/pattern=(.*?), (?:requires-body|binary-body-mode|max-size|timeout|argument|script-path)=/);
      const script = line.match(/script-path=([^,\s]+)/);
      if (!pattern || !script) throw new Error('Unsupported script entry in ' + file);
      module.hooks.push({name: line.split(' = ')[0], pattern: new RegExp(pattern[1]),
        type: line.includes('type=http-response') ? 'response' : 'request',
        requiresBody: /requires-body=true/.test(line),
        binary: /binary-body-mode=true/.test(line) || app === 'youtube', source: localSource(script[1])});
    }
  }
  modules.push(module);
}

function body(record, side) {
  const details = record[side];
  const relative = details && (details.exact_body_path || details.body_path);
  if (!relative) return null;
  const file = path.resolve(decoded, relative);
  if (!file.startsWith(decoded + path.sep)) throw new Error('Body path is outside decoded/');
  return fs.readFileSync(file);
}

function safePath(value) {
  return value.replace(/\/[a-f\d]{16,}/gi, '/:asset').replace(/\/\d{8,}(?=\/|$)/g, '/:id');
}

function replay(hook, record, url) {
  const response = hook.type === 'response' ? body(record, 'response') : null;
  const request = body(record, 'request');
  if (hook.requiresBody && !response) return {name: hook.name, type: hook.type, outcome: 'no-body'};
  const results = [];
  let logLines = 0;
  const context = {$argument: 'debug=false',
    $request: {url, method: record.method || 'GET', body: request ? request.toString('utf8') : ''},
    console: {log: () => { logLines++; }}, $done: value => results.push(value)};
  if (hook.type === 'response') {
    context.$response = {status: record.status, headers: {'Content-Type': record.response?.content_type || ''},
      body: hook.binary ? new Uint8Array(response || []) : (response || Buffer.alloc(0)).toString('utf8')};
  }
  try {
    vm.runInNewContext(hook.source, context, {timeout: 3000, microtaskMode: 'afterEvaluate'});
    if (results.length !== 1) return {name: hook.name, type: hook.type, outcome: 'callback-count', count: results.length};
    const result = results[0] || {};
    const local = result.response && typeof result.response === 'object';
    const value = local ? result.response : result;
    const modified = Object.prototype.hasOwnProperty.call(value, 'body');
    let changed = false;
    if (modified) {
      const bytes = typeof value.body === 'string' ? Buffer.from(value.body) : Buffer.from(value.body || []);
      changed = local || !response || !bytes.equals(response);
    }
    return {name: hook.name, type: hook.type, outcome: local ? 'local-response' : changed ? 'body-changed' : 'unchanged',
      changedBody: changed, changedHeaders: !!value.headers, logLines};
  } catch (error) {
    // Store the error type, not script messages that might contain user content.
    return {name: hook.name, type: hook.type, outcome: 'error', error: error.name};
  }
}

const stats = Object.fromEntries(modules.map(m => [m.app, {records: 0, uniqueMatches: 0, domainMatches: 0,
  rewriteMatches: 0, scriptMatches: 0, replayChanged: 0, replayErrors: 0}]));
const matches = [];
let records = 0;
for (const line of fs.readFileSync(input, 'utf8').split('\n')) {
  if (!line.trim()) continue;
  const record = JSON.parse(line);
  if (record.decode_status === 'invalid-record') continue;
  records++;
  let url;
  try { url = new URL(record.uri || '/', 'https://' + record.host); } catch { continue; }
  for (const module of modules) {
    const total = stats[module.app];
    total.records++;
    const domain = module.domains.some(d => url.hostname === d.host || d.kind === 'DOMAIN-SUFFIX' && url.hostname.endsWith('.' + d.host));
    const rewrites = module.rewrites.filter(r => r.pattern.test(url.href));
    const hooks = module.hooks.filter(h => h.pattern.test(url.href));
    if (!domain && !rewrites.length && !hooks.length) continue;
    total.uniqueMatches++;
    total.domainMatches += Number(domain);
    total.rewriteMatches += Number(rewrites.length > 0);
    total.scriptMatches += hooks.length;
    const replays = hooks.map(h => replay(h, record, url.href));
    total.replayChanged += replays.filter(r => r.changedBody).length;
    total.replayErrors += replays.filter(r => ['error', 'callback-count'].includes(r.outcome)).length;
    matches.push({seq: record.seq, app: module.app, host: url.hostname, path: safePath(url.pathname),
      domainReject: domain, rewriteActions: rewrites.map(r => r.action), replays});
  }
}
const report = {input, records, notes: [
  'Offline rule matches and isolated script replays do not prove live routing or on-device ad removal.',
  'Modules are independently applied to the mixed input; shared SDK counts cannot be attributed to an app.',
  'domainMatches, rewriteMatches and scriptMatches can overlap; uniqueMatches counts each module/record once.',
  'Request and response hooks are replayed independently; this does not reproduce engine execution order.',
  'Capture modules, network calls, PCAP files and TLS keys are not used.'
], stats, matches};
fs.writeFileSync(output, JSON.stringify(report, null, 2) + '\n');
process.stdout.write(JSON.stringify({output, records, stats}, null, 2) + '\n');
