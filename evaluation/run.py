"""Evaluate ranking and negative queries separately; relevance labels are intentionally small."""
import json
from pathlib import Path
from backend.retrieval import lexical_search, vector_search

ROOT=Path(__file__).parent

def retrieval_metrics(search, cases, k=3):
    per_case=[]
    for case in cases:
        found=list(dict.fromkeys(item['id'] for item in search(case['question'],k)))
        expected=set(case['relevant'])
        if expected:
            recall=len(set(found) & expected)/len(expected)
            first=next((i for i,x in enumerate(found,1) if x in expected),None)
            per_case.append({'case':case['id'],'expected':sorted(expected),'found':found,'recall_at_k':recall,'precision_at_k':len(set(found) & expected)/k,'reciprocal_rank':1/first if first else 0})
        else:
            per_case.append({'case':case['id'],'expected':[],'found':found,'abstained':not bool(found)})
    positive=[x for x in per_case if x['expected']]
    negative=[x for x in per_case if not x['expected']]
    return {'k':k,'positive_cases':len(positive),'negative_cases':len(negative),
            'mean_recall_at_k':sum(x['recall_at_k'] for x in positive)/len(positive) if positive else None,
            'mean_reciprocal_rank':sum(x['reciprocal_rank'] for x in positive)/len(positive) if positive else None,
            'mean_precision_at_k':sum(x['precision_at_k'] for x in positive)/len(positive) if positive else None,
            'negative_abstention_rate':sum(x['abstained'] for x in negative)/len(negative) if negative else None,
            'cases':per_case}

def main():
    cases=json.loads((ROOT/'retrieval_cases.json').read_text(encoding='utf-8-sig'))
    result={'corpus':'documentación de ejemplo v2','retrieval_cases':len(cases),'lexical':retrieval_metrics(lexical_search,cases),'vector':retrieval_metrics(vector_search,cases), 'note':'Pocas etiquetas; las consultas negativas miden si la búsqueda devuelve algún resultado, no si son útiles. No generalizar.'}
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__': main()


