"""Aggregate saved manual judgments and measured runs; never score via keyword guesses."""
import json,statistics
from pathlib import Path
ROOT=Path('outputs/model_selection_20261101')
def statistics_for(model, rows, paths):
    samples=[];warm=[]
    for path in paths:
        data=json.loads(path.read_text())
        predictions=data['predictions']
        samples.extend(predictions)
        warm.extend(r['seconds'] for r in predictions[1:] if 'error' not in r)
    valid_memory=[r['memory']['peak_ollama_rss_bytes'] for r in samples if r.get('memory',{}).get('sampler_version')==2]
    return dict(model=model,cases_reviewed=len(rows),fidelity_points=sum(r[1] for r in rows),coverage_points=sum(r[2] for r in rows),fully_supported=sum(r[1]==2 for r in rows),material_errors_or_rejections=sum(r[1]==0 for r in rows),warm_median_seconds=round(statistics.median(warm),1) if warm else None,peak_rss_gib=round(max(valid_memory)/2**30,2) if valid_memory else None,errors=sum('error' in r for r in samples),truncations=sum(r.get('result',{}).get('done_reason')=='length' for r in samples),runtime_versions=sorted(set(r.get('runtime',{}).get('version','unknown') for r in samples)))

def main():
    screen=json.loads((ROOT/'screen_reviews.json').read_text())['reviews']
    final=json.loads((ROOT/'final_reviews.json').read_text())['reviews']
    result={'original_prompt_screen':[],'original_prompt_expanded':[],'grounded_v2':[]}
    for model,rows in screen.items():
        stem=model.replace(':','_')
        result['original_prompt_screen'].append(statistics_for(model,rows,[ROOT/(stem+'_screen.json')]))
        if model in final:
            result['original_prompt_expanded'].append(statistics_for(model,rows+final[model],[ROOT/(stem+'_screen.json'),ROOT/(stem+'_final.json')]))
    if (ROOT/'grounded_v2_reviews.json').exists():
        for model,rows in json.loads((ROOT/'grounded_v2_reviews.json').read_text())['reviews'].items():
            result['grounded_v2'].append(statistics_for(model,rows,[ROOT/(model.replace(':','_')+'_grounded_v2_probe.json')]))
    (ROOT/'comparison_metrics.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))
if __name__=='__main__': main()
