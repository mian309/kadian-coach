// Run from the repository root after frontend npm ci. No network/fonts are fetched.
const fs = require('fs');
const katex = require('../frontend/node_modules/katex');
const cases = JSON.parse(fs.readFileSync('evaluation/formula-ocr/cases.json', 'utf8')).filter(c => !c.plain_text);
fs.mkdirSync('output/formula-ocr', { recursive: true });
const html = '<!doctype html><meta charset="utf-8"><link rel="stylesheet" href="/frontend/node_modules/katex/dist/katex.min.css"><style>body{margin:0;background:transparent}.formula{display:table;font-size:32px;padding:20px;background:white;color:black;margin:10px}</style>' + cases.map(c => `<div class="formula" id="${c.id}">${katex.renderToString(c.latex, { displayMode: true, throwOnError: true })}</div>`).join('');
fs.writeFileSync('output/formula-ocr/fixtures.html', html);
