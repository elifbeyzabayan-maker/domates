import json, subprocess, sys
B=[l.split('=',1)[1].strip() for l in open('.env') if l.startswith('REMOTION_BROWSER_EXECUTABLE')][0]
DB='dust-bowl-black-sunday'; AN='alfred-nobel'
N={"background":"assets/images/wikimedia-commons-173403-thumb.jpg","position":"0% 50%","vignette":False,"tag":"","align":"right","shade":0.6}
MED={"src":"assets/images/wikimedia-commons-17462032-crop.jpg","x":47,"y":78,"size":220}
V={
 'dust-A':(DB,{"background":"assets/images/loc-2017760335-thumb.jpg","tint":"amber","vignette":False,"tag":"","fontSize":112,"lines":["IT WASN'T","THE *WEATHER*"],"shade":0.8}),
 'dust-B':(DB,{"background":"assets/images/loc-2017768824.jpg","position":"70% 40%","tint":"amber","vignette":True,"tag":"","fontSize":150,"highlight":"box","lines":["*MAN-MADE*","DISASTER"],"badge":"1935"}),
 'dust-C':(DB,{"background":"assets/images/loc-2017768824.jpg","position":"75% 40%","tint":"blood","vignette":True,"tag":"","fontSize":140,"highlight":"box","lines":["THE SKY","WENT *BLACK*"],"shade":0.9}),
 'dust-B1':(DB,{"background":"assets/images/loc-2017759523.jpg","position":"65% 50%","tint":"amber","vignette":True,"tag":"","fontSize":150,"lines":["*MAN-MADE*","DISASTER"],"shade":1}),
 'dust-B2':(DB,{"background":"assets/images/loc-2017759523.jpg","position":"60% 35%","zoom":1.1,"tint":"sepia","vignette":True,"tag":"","fontSize":160,"valign":"bottom","lines":["*MAN-MADE*","DISASTER"],"shade":1}),
 'dust-B3':(DB,{"background":"assets/images/loc-2017759523.jpg","position":"70% 40%","tint":"blood","vignette":True,"tag":"","fontSize":140,"highlight":"box","valign":"top","lines":["*MAN-MADE*","DISASTER"],"shade":1}),
 'dust-B4':(DB,{"background":"assets/images/thumb-plow-vs-storm.jpg","tint":"amber","tag":"","fontSize":150,"valign":"top","lines":["*MAN-MADE*","DISASTER"],"shade":0.75}),
 'dust-B5':(DB,{"background":"assets/images/thumb-plow-vs-storm.jpg","tint":"sepia","tag":"","fontSize":150,"valign":"top","highlight":"box","lines":["*MAN-MADE*","DISASTER"],"shade":0.75}),
 'dust-B6':(DB,{"background":"assets/images/thumb-plow-vs-storm.jpg","tint":"amber","tag":"","fontSize":150,"valign":"bottom","lines":["*MAN-MADE*","DISASTER"],"shade":0.85}),
 'dust-B7':(DB,{"background":"assets/images/thumb-plow-vs-storm.jpg","tint":"sepia","contrast":1.0,"tag":"","fontSize":150,"valign":"top","lines":["*MAN-MADE*","DISASTER"],"shade":0.55}),
 'dust-B8':(DB,{"background":"assets/images/thumb-plow-vs-storm.jpg","tint":"none","tag":"","fontSize":150,"valign":"top","lines":["*MAN-MADE*","DISASTER"],"shade":0.55}),
 'dust-B9':(DB,{"background":"assets/images/thumb-plow-vs-storm.jpg","tint":"amber","contrast":0.95,"tag":"","fontSize":150,"valign":"top","highlight":"box","lines":["*MAN-MADE*","DISASTER"],"shade":0.55}),
 'nobel-A':(AN,{**N,"tint":"cold","fontSize":118,"lines":["HE READ","HIS OWN","*OBITUARY*"]}),
 'nobel-B':(AN,{**N,"tint":"sepia","fontSize":108,"highlight":"box","lines":["\"MERCHANT","OF *DEATH*\""],"badge":"1888"}),
 'nobel-C':(AN,{**N,"tint":"blood","fontSize":124,"lines":["DYNAMITE","→ *PEACE*"],"inset":MED}),
}
for k in (sys.argv[1:] or V):
    slug,p=V[k]
    subprocess.run(['npx','remotion','still','src/index.ts','Thumbnail',f'out/thumb-v2/{k}.png',f'--public-dir=projects/{slug}',f'--browser-executable={B}','--props='+json.dumps(p),'--log=error'],check=True)
