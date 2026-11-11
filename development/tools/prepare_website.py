from pathlib import Path
import shutil,json
P=Path('E:/Codex-Projects/Mitsureku v2/release-work/deployment/cloudflare');W=Path('E:/Codex-Projects/MetaStability-Mitsukeru/website');F=Path('E:/Codex-Projects/MetaStability-x-Mitsukeru-v2/app/web')
for name,domains in [('metastability',['metastability.tech','www.metastability.tech']),('mitsukeru',['mitsukeru.metastability.tech'])]:
 public=P/name/'public';public.mkdir(parents=True,exist_ok=True)
 if name=='metastability':
  for item in (W/'dist').iterdir():
   if item.name=='mitsukeru':continue
   if item.is_dir():shutil.copytree(item,public/item.name,dirs_exist_ok=True)
   else:shutil.copy2(item,public/item.name)
  shutil.copytree(F,public/'mitsukeru',dirs_exist_ok=True)
 else:shutil.copytree(F,public,dirs_exist_ok=True)
 config={'name':'ms-'+name,'account_id':'b3e39f35d2a3a1776ebf57d4b003a5f3','compatibility_date':'2026-11-08','workers_dev':True,'preview_urls':False,'main':'../edge.mjs','assets':{'directory':'./public','binding':'ASSETS','run_worker_first':['/api/*']},'routes':[{'pattern':d,'custom_domain':True} for d in domains],'observability':{'enabled':True,'head_sampling_rate':0.1}}
 profile=json.loads((P.parent/'hosting-profile.json').read_text())
 config['vars']={'ENGINE_ORIGIN':profile['engine_origin'],'DAYTONA_SANDBOX_ID':profile['sandbox_id'],'DAYTONA_ORGANIZATION_ID':profile['organization_id']}
 (P/name/'wrangler.jsonc').write_text(json.dumps(config,indent=2)+'\n')
print('Prepared existing-company website plus polished V2 on both existing Workers')

# Bundle the product modules and fingerprint changed entry assets for consistent deployments.
import subprocess
subprocess.run(['C:/Program Files/nodejs/node.exe',str(P.parents[1]/'tools/fingerprint_website.cjs')],check=True,cwd=P.parents[1])

# Serve the tiny set of fingerprinted entry routes from the versioned Worker; media remains static.
bundle=json.loads((P.parents[1]/'tests/results/website-bundle.json').read_text())
for name in ('metastability','mitsukeru'):
 config_path=P/name/'wrangler.jsonc'
 config=json.loads(config_path.read_text())
 prefix='/mitsukeru/' if name=='metastability' else '/'
 routes=['/api/*',prefix,prefix+'index.html',prefix+bundle['script'],prefix+bundle['style']]
 if name=='metastability':routes.append('/mitsukeru')
 config['assets']['run_worker_first']=routes
 config_path.write_text(json.dumps(config,indent=2)+'\n')
print('Configured fingerprinted entry routes with static media delivery.')
