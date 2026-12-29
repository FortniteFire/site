"""Reads how the last 50 posts and today's Stories did and saves it encrypted in ig/stats/ (this repository is public).
Never reads messages or comment texts. Environment as in publish.py."""
import os,json,subprocess,urllib.request,urllib.parse,urllib.error
from datetime import datetime,timezone
GRAPH=os.environ.get('GRAPH','https://graph.facebook.com/v26.0'); ME=os.environ['IG_USER']; miss=set()
FEED='views,reach,likes,comments,saved,shares,total_interactions,follows,profile_visits'
WANT={'REELS':'views,reach,likes,comments,saved,shares,ig_reels_avg_watch_time,reels_skip_rate','STORY':'views,reach,replies,shares,navigation,follows,profile_visits'}
def get(path,**f):
    r=urllib.request.Request(f'{GRAPH}/{path}?'+urllib.parse.urlencode(f),headers={'Authorization':'Bearer '+os.environ['IG_TOKEN']}); return json.load(urllib.request.urlopen(r,timeout=60))
def numbers(i,names):
    try: return {x['name']:x['values'][0]['value'] if x.get('values') else x.get('total_value',{}).get('value') for x in get(f'{i}/insights',metric=names)['data']}
    except urllib.error.HTTPError:
        if ',' not in names: miss.add(names); return {}
        o={}
        for n in names.split(','): o|=numbers(i,n)
        return o
def main():
    now=datetime.now(timezone.utc); F='id,caption,media_type,media_product_type,timestamp,permalink'
    posts=get(ME+'/media',fields=F,limit=50)['data']+get(ME+'/stories',fields=F)['data']
    for p in posts: p['numbers']=numbers(p['id'],WANT.get(p.get('media_product_type'),FEED))
    d={'read':now.isoformat(timespec='seconds'),'account':get(ME,fields='followers_count,media_count'),'posts':posts}; os.makedirs('ig/stats',exist_ok=True); out=f'ig/stats/{now:%Y-%m-%d-%H}.pem'
    subprocess.run(['openssl','cms','-encrypt','-binary','-aes256','-outform','PEM','-out',out,'ig/stats-cert.pem'],input=json.dumps(d).encode(),check=True)
    print('Read',len(posts),'posts.','Not available: '+', '.join(sorted(miss)) if miss else '')
    if os.environ.get('NOGIT'): return
    for c in(['git','add','ig/stats'],['git','commit','-qm','Instagram: numbers'],['git','pull','-q','--rebase'],['git','push','-q']): subprocess.run(c,check=True)
main()
