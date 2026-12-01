const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const expected = [
  { alias: 'cross-spawn-v6', version: '6.0.7', integrity: 'sha512-n0YXXOyVjb+5jUAYaqdDaw8LuwC1q94FPoeXAtGgcpHi6uo/eq8LJfN22Ssq8FfcALRit3pEKI6WQsWGx5Nj5A==' },
  { alias: 'cross-spawn-v7', version: '7.1.2', integrity: 'sha512-8BPK2r+sKWC8sDinRwLwrFMq2lXTBBwzYYEB9LiCznfMurOi4FOvQflq3XOLGG+HPdMSVpe+k/s96+AtDEOgPg==' },
];

const lock = JSON.parse(fs.readFileSync(path.join(__dirname, 'package-lock.json'), 'utf8'));
const platform = process.argv.includes('--require-windows') ? 'win32' : process.platform;
assert.equal(process.platform, platform);
for (const { alias, version, integrity } of expected) {
  const entry = lock.packages['node_modules/' + alias];
  assert.equal(entry.name, 'cross-spawn');
  assert.equal(entry.version, version);
  assert.equal(entry.integrity, integrity);
  assert.equal(entry.resolved, 'https://registry.npmjs.org/cross-spawn/-/cross-spawn-' + version + '.tgz');
  assert.equal(require(alias + '/package.json').version, version);
  const result = require(alias).sync(process.execPath, ['-e', 'process.stdout.write(process.argv[1])', 'purama-ok'], { encoding: 'utf8' });
  assert.ifError(result.error);
  assert.equal(result.status, 0);
  assert.equal(result.stdout, 'purama-ok');
  assert.equal(result.stderr, '');
  console.log(JSON.stringify({ platform: process.platform, node: process.version, version, integrity, status: result.status, stdout: result.stdout }));
}
