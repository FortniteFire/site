"""Posts what is due from ig/queue/*.json to Instagram (official API). Runs in GitHub Actions; the token is only in the secret IG_TOKEN.
A post is written down in ig/posted.json and pushed BEFORE it is published, so a crash can skip a post but never send it twice.
python3 publish.py [--dry | --check]    Environment: IG_TOKEN, IG_USER (account id), SITE (public address of the files), GRAPH (tests only)."""
import os,sys,json,glob,time,subprocess,urllib.request,urllib.parse,urllib.error
from datetime import datetime,timezone,timedelta
DRY='--dry' in sys.argv; GRAPH=os.environ.get('GRAPH','https://graph.facebook.com/v26.0'); SITE=os.environ.get('SITE','https://riftvesting.com/ig/')
LATE=timedelta(hours=3); WAIT=float(os.environ.get('WAIT','15')); POSTED='ig/posted.json'
def api(path,method='POST',**f):
    q=urllib.parse.urlencode({k:v for k,v in f.items() if v is not None}); h={'Authorization':'Bearer '+os.environ['IG_TOKEN']}
    r=urllib.request.Request(GRAPH+'/'+path+('?'+q if method=='GET' else ''),data=q.encode() if method=='POST' else None,headers=h,method=method)
    try: return json.load(urllib.request.urlopen(r,timeout=60))
    except urllib.error.HTTPError as x:
        m=json.loads(x.read() or b'{}').get('error',{}); raise SystemExit(f"Instagram refused {path.split('/')[-1]}: {m.get('code')} {m.get('message')}")
def check(p):
    e=[]; n=len(p['media']); u=[SITE+m for m in p['media']+([p['cover']] if p.get('cover') else [])]
    if p['type'] not in('image','carousel','reel','story'): e.append('unknown type')
    if p['type']=='carousel' and not 2<=n<=10 or p['type']!='carousel' and n!=1: e.append('wrong number of files')
    if len(p.get('caption',''))>2200 or p.get('caption','').count('#')>5 and p['type']!='story': e.append('caption too long or more than 5 hashtags')
    if p['type']!='story' and not p.get('caption'): e.append('no caption')
    for x in u:
        try:
            r=urllib.request.urlopen(urllib.request.Request(x,method='HEAD'),timeout=30); t=r.headers.get_content_type(); z=int(r.headers.get('Content-Length',0)); v=x.endswith('.mp4')
            if t!=('video/mp4' if v else 'image/jpeg') or z>(100e6 if v else 8e6) or not z: e.append(f'bad file {x} {t} {z}')
        except Exception as q: e.append(f'cannot open {x}: {q}')
    return e
def ready(c):
    for _ in range(40):
        s=api(c,'GET',fields='status_code,status')
        if s.get('status_code')=='FINISHED': return
        if s.get('status_code') in('ERROR','EXPIRED'): raise SystemExit(f'Instagram could not process the file: {s}')
        time.sleep(WAIT)
    raise SystemExit('Instagram took too long')
def publish(p):
    me=os.environ['IG_USER']; u=[SITE+m for m in p['media']]; cap=p.get('caption'); alt=p.get('alt') or [None]*len(u); t=p['type']
    if t=='image': c=api(me+'/media',image_url=u[0],caption=cap,alt_text=alt[0])
    elif t=='reel': c=api(me+'/media',media_type='REELS',video_url=u[0],caption=cap,share_to_feed='true',cover_url=SITE+p['cover'] if p.get('cover') else None)
    elif t=='story': c=api(me+'/media',media_type='STORIES',**{'video_url' if u[0].endswith('.mp4') else 'image_url':u[0]})
    else:
        k=[api(me+'/media',image_url=x,is_carousel_item='true',alt_text=a)['id'] for x,a in zip(u,alt)]
        for x in k: ready(x)
        c=api(me+'/media',media_type='CAROUSEL',children=','.join(k),caption=cap)
    ready(c['id']); return api(me+'/media_publish',creation_id=c['id'])['id']
def save(d,msg):
    json.dump(d,open(POSTED,'w'),indent=1)
    if os.environ.get('NOGIT'): return
    for c in(['git','add',POSTED],['git','commit','-qm',msg],['git','pull','-q','--rebase'],['git','push','-q']): subprocess.run(c,check=True)
def main():
    if '--check' in sys.argv: return print('Key works for @'+api(os.environ['IG_USER'],'GET',fields='username')['username'])
    if os.path.exists('ig/PAUSED'): return print('Paused')
    done=json.load(open(POSTED)) if os.path.exists(POSTED) else {}; now=datetime.fromisoformat(os.environ['NOW']) if 'NOW' in os.environ else datetime.now(timezone.utc)
    q=sorted((p for f in glob.glob('ig/queue/*.json') for p in json.load(open(f)) if p['id'] not in done),key=lambda p:p['at'])
    due=[p for p in q if timedelta(0)<=now-datetime.fromisoformat(p['at'])<LATE]
    if DRY:
        bad=0
        for p in q: e=check(p); bad+=bool(e); print(p['id'],p['at'],p['type'],'OK' if not e else e)
        return sys.exit(bool(bad))
    if not due: return print('Nothing due')
    p=due[0]; e=check(p)      # one per run, so nothing goes out in a burst
    done[p['id']]={'at':now.isoformat(timespec='seconds'),'state':'skipped' if e else 'started'}; save(done,'Instagram: '+p['id'])
    if e: raise SystemExit(f"{p['id']} skipped: {e}")
    done[p['id']].update(state='posted',media=publish(p)); save(done,'Instagram: '+p['id']+' posted'); print('Posted',p['id'])
main()
