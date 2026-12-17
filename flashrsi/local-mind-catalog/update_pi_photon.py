import json, shutil, time
from pathlib import Path
ts=time.strftime("%Y%m%d-%H%M%S")
mp=Path.home()/'.pi/agent/models.json'
sp=Path.home()/'.pi/agent/settings.json'
shutil.copy2(mp, str(mp)+'.bak-photon-'+ts)
shutil.copy2(sp, str(sp)+'.bak-photon-'+ts)
m=json.loads(mp.read_text())
m.setdefault('providers',{})['photon-local']={
  'baseUrl':'http://127.0.0.1:18082/v1',
  'api':'openai-completions',
  'apiKey':'local-photon',
  'models':[{
    'id':'inkling-2-mini-unlock-photon',
    'name':'Inkling-2-Mini-Unlock PHOTON (adablue CPU, 16 threads, 64K)',
    'reasoning':False,
    'input':['text'],
    'cost':{'input':0,'output':0,'cacheRead':0,'cacheWrite':0},
    'contextWindow':65536,
    'maxTokens':2048,
    'compat':{
      'supportsStore':False,
      'supportsDeveloperRole':False,
      'maxTokensField':'max_tokens',
      'thinkingFormat':'deepseek',
      'supportsReasoningEffort':False,
      'supportsStrictMode':False
    }
  }]
}
mp.write_text(json.dumps(m,indent=2)+'\n')
s=json.loads(sp.read_text())
s['defaultProvider']='photon-local'
s['defaultModel']='inkling-2-mini-unlock-photon'
s['defaultThinkingLevel']='off'
sp.write_text(json.dumps(s,indent=2)+'\n')
print('pi config updated; backups',ts)
