const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const esbuild=require('E:/Codex-Projects/MetaStability-Mitsukeru/website/node_modules/esbuild/lib/main.js');
const source=path.resolve('E:/Codex-Projects/MetaStability-x-Mitsukeru-v2/app/web');
const result=esbuild.buildSync({entryPoints:[path.join(source,'app.js')],bundle:true,write:false,format:'esm',target:['chrome110','edge110','firefox115','safari17'],minify:false,charset:'utf8',legalComments:'inline'});
const js=result.outputFiles[0].contents,css=fs.readFileSync(path.join(source,'repair.css'));
const digest=data=>crypto.createHash('sha256').update(data).digest('hex').slice(0,16);
const script='product-'+digest(js)+'.js',style='refinement-'+digest(css)+'.css';
const index=fs.readFileSync(path.join(source,'index.html'),'utf8').replace('./app.js','./'+script).replace('./repair.css','./'+style);
for(const directory of ['deployment/cloudflare/metastability/public/mitsukeru','deployment/cloudflare/mitsukeru/public']){
 fs.writeFileSync(path.join(directory,script),js);fs.writeFileSync(path.join(directory,style),css);
 fs.writeFileSync(path.join(directory,'index.html'),index);
 fs.writeFileSync(path.join(directory,'release.json'),JSON.stringify({script,style,bundleSha256:crypto.createHash('sha256').update(js).digest('hex')},null,2));
}
const release={script,style,html:index,js:Buffer.from(js).toString('utf8'),css:css.toString('utf8')};
fs.writeFileSync('deployment/cloudflare/frontend-release.mjs','export default '+JSON.stringify(release)+';\n');
fs.writeFileSync('tests/results/website-bundle.json',JSON.stringify({script,style,bytes:js.length},null,2));
console.log(JSON.stringify({script,style,bytes:js.length}));
