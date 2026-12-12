const fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(require('node:path').join(__dirname,'../app.js'),'utf8');
const ex=JSON.parse(source.match(/^var EX=(.*);$/m)[1]);
const fn=source.slice(source.indexOf('function chunksOf('),source.indexOf('var VOICE='));
const scope={};vm.createContext(scope);vm.runInContext(fn,scope);
const captions=[...new Set(Object.values(ex).flatMap(e=>e.shots.flatMap(s=>scope.chunksOf(s.sub))))];
const output=process.argv.includes('--spoken')?captions.map(text=>[text,scope.speakText(text)]):captions;
process.stdout.write(JSON.stringify(output));
