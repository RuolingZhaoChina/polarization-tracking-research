from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from cache import Config,Catalog
from verified_replica_release import dehydrate_verified
cat=Catalog(Config.load())
try:
 result=dehydrate_verified(cat,sys.argv[1]);result['passed']=True
except Exception as e:result={'passed':False,'failure':str(e)}
finally:cat.close()
print(json.dumps(result),flush=True)
