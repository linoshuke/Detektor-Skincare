# add a simple demo script and smoke test
import json
from agent.core import SkincareAgent
agent=SkincareAgent()
queries=[
 'cek halal dan expired azarine hydrasoothe sunscreen',
 'cek kandungan somethinc peeling',
]
for q in queries:
    r=agent.run(q, auto_approve=True)
    print('---SUMMARY---')
    print(json.dumps({'q':q,'product':(r.product.name if r.product else None),'risk':r.verdict.get('overall_risk'),'flags':r.verdict.get('ingredient_flags')}, ensure_ascii=False))
