#!/usr/bin/env node
'use strict';

// Compare actual reject coverage, independently of script matches or replay success.
const fs = require('fs');
const path = require('path');
const crypto = require('crypto');
const {execFileSync} = require('child_process');

const args = process.argv.slice(2);
const app = args.shift();
const inputArgument = args.shift();
if (!app || !/^[a-z0-9_-]+$/.test(app) || !inputArgument || inputArgument.startsWith('--')) {
  process.stderr.write('Usage: node tools/compare_http_module_rules.cjs APP decoded/index.jsonl [--baseline GIT_REF] [--candidate MODULE_OR_ZIP] [--output FILE]\n');
  process.exit(2);
}
const root = path.resolve(__dirname, '..');
const input = path.resolve(inputArgument);
const relative = `${app}/${app}-adblock.sgmodule`;
let baseline = 'HEAD';
let candidate = path.join(root, relative);
let output = path.join(path.dirname(input), `${app}-reject-comparison.json`);
while (args.length) {
  const option = args.shift();
  if (option === '--baseline' && args.length) baseline = args.shift();
  else if (option === '--candidate' && args.length) candidate = path.resolve(args.shift());
  else if (option === '--output' && args.length) output = path.resolve(args.shift());
  else throw new Error('Unknown or incomplete option: ' + option);
}
if (baseline.startsWith('-') || !/^[A-Za-z0-9_./~^@{}-]+$/.test(baseline)) {
  throw new Error('Invalid baseline revision');
}

function parse(source) {
  const domains = [], rewrites = [], unsupportedRules = [];
  const domainRules = [], rewriteRules = [], forceHosts = [], mitmHosts = [];
  let section = '';
  for (const raw of source.split('\n')) {
    const line = raw.trim();
    if (line.startsWith('[')) { section = line.slice(1, -1); continue; }
    if (!line || line.startsWith('#')) continue;
    if (section === 'Rule') {
      const [kind, host, action] = line.split(',').map(x => x.trim());
      if (/^DOMAIN(?:-SUFFIX)?$/.test(kind) && action === 'REJECT') {
        domains.push({kind, host});
        domainRules.push(line);
      }
      else unsupportedRules.push(line);
    }
    if (section === 'URL Rewrite') {
      const split = line.lastIndexOf(' - ');
      if (line.startsWith('^') && split >= 0 && /^reject(?:-|$)/.test(line.slice(split + 3))) {
        rewrites.push(new RegExp(line.slice(0, split)));
        rewriteRules.push(line);
      } else unsupportedRules.push(line);
    }
    if (section === 'General' && /^force-http-engine-hosts\s*=/.test(line)) {
      forceHosts.push(...line.slice(line.indexOf('=') + 1).split(',').map(s => s.trim()).filter(Boolean));
    }
    if (section === 'MITM' && /^hostname\s*=/.test(line)) {
      mitmHosts.push(...line.slice(line.indexOf('=') + 1).replace(/%APPEND%/g, '')
        .split(',').map(s => s.trim()).filter(Boolean));
    }
  }
  return {version: (source.match(/^#!version=(.*)$/m) || [])[1], domains, rewrites, unsupportedRules,
    domainRules, rewriteRules, forceHosts, mitmHosts};
}
const beforeSource = execFileSync('git', ['show', `${baseline}:${relative}`], {cwd: root, encoding: 'utf8'});
// Read the one module entry in memory; do not extract or overwrite the working tree.
const afterSource = path.extname(candidate).toLowerCase() === '.zip'
  ? execFileSync('unzip', ['-p', candidate, relative], {encoding: 'utf8', maxBuffer: 8 * 1024 * 1024})
  : fs.readFileSync(candidate, 'utf8');
const before = parse(beforeSource);
const after = parse(afterSource);
const removed = key => before[key].filter(value => !after[key].includes(value));
const addedValues = key => after[key].filter(value => !before[key].includes(value));
const configurationChanges = Object.fromEntries(['domainRules', 'rewriteRules', 'forceHosts', 'mitmHosts']
  .map(key => [key, {removed: removed(key), added: addedValues(key)}]));
function rejected(module, url) {
  return module.domains.some(d => url.hostname === d.host ||
    d.kind === 'DOMAIN-SUFFIX' && url.hostname.endsWith('.' + d.host)) ||
    module.rewrites.some(r => r.test(url.href));
}
function evidence(record, url) {
  const pathname = url.pathname.replace(/\/[a-f\d]{16,}/gi, '/:asset')
    .replace(/\/\d{8,}(?=\/|$)/g, '/:id');
  return {seq: record.seq, host: url.hostname, path: pathname,
    windowActivityMarker: !!url.searchParams.get('window_activity_id')};
}
let records = 0, skippedRecords = 0, beforeRejected = 0, afterRejected = 0;
const lost = [], added = [];
for (const line of fs.readFileSync(input, 'utf8').split('\n')) {
  if (!line.trim()) continue;
  const record = JSON.parse(line);
  if (record.decode_status === 'invalid-record') { skippedRecords++; continue; }
  let url;
  try {
    if (!record.host) throw new Error('Missing host');
    url = new URL(record.uri || '/', 'https://' + record.host);
  } catch { skippedRecords++; continue; }
  records++;
  const a = rejected(before, url), b = rejected(after, url);
  beforeRejected += Number(a);
  afterRejected += Number(b);
  if (a && !b) lost.push(evidence(record, url));
  if (!a && b) added.push(evidence(record, url));
}
const summary = {app, baseline, candidate, beforeVersion: before.version, afterVersion: after.version,
  records, skippedRecords, beforeRejected, afterRejected, lostRejects: lost.length, addedRejects: added.length};
const report = {...summary, input, module: relative, lost, added, configurationChanges,
  sourceHashes: {before: crypto.createHash('sha256').update(beforeSource).digest('hex'),
    after: crypto.createHash('sha256').update(afterSource).digest('hex')},
  unsupportedRules: {before: before.unsupportedRules, after: after.unsupportedRules},
  notes: ['Only DOMAIN/DOMAIN-SUFFIX REJECT and URL reject actions are compared. Unsupported rules are listed.',
    'Script matching, local responses, response changes and SDK calls do not count as rejection.',
    'This is offline coverage on supplied records, not live engine order, app attribution or proof of ad removal.',
    'No body, headers or query values are included in the report.']};
fs.mkdirSync(path.dirname(output), {recursive: true});
fs.writeFileSync(output, JSON.stringify(report, null, 2) + '\n');
process.stdout.write(JSON.stringify({...summary, unsupportedRules: before.unsupportedRules.length + after.unsupportedRules.length,
  output}, null, 2) + '\n');
