"""Exercise actual app summarization, saving prompts and every call without modifying history."""
import argparse, json, time
from pathlib import Path
from unittest.mock import patch
import requests
from core.llm_client import query_llm_result, unload_model
from core.summarizer import summarize_transcript
from core.prompts import PROMPT_REVISION
from core.text_chunker import chunk_text


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--model',required=True)
    parser.add_argument('--case-ids', nargs='+')
    parser.add_argument('--run-label', default='')
    args=parser.parse_args()
    root=Path('outputs/model_selection_20261101')
    target=root/(args.model.replace(':','_')+('_'+args.run_label if args.run_label else '')+'_application_acceptance.json')
    if target.exists(): raise FileExistsError(target)
    cases=json.loads((root/'acceptance_cases.json').read_text())
    cases.append({'id':'long_lecture','text':(root/'long_lecture_acceptance.txt').read_text(), 'expect':['Leela implementation; Farhan review','Monday 10 AM overrides Friday noon','20 transfer: 100/50 to 80/70; rollback 100/50','Planned tests not measured results; no deployment/security claim']})
    if args.case_ids: cases=[c for c in cases if c['id'] in args.case_ids]
    report={'model':args.model,'prompt_revision':PROMPT_REVISION,'registry':requests.get('http://localhost:11434/api/tags',timeout=10).json(),'runtime':requests.get('http://localhost:11434/api/version',timeout=10).json(),'predictions':[]}
    for case in cases:
        row={**case,'chunks':len(chunk_text(case['text'])),'calls':[]}
        def tracked(prompt,model=None,options=None):
            result=query_llm_result(prompt,model=model,options=options)
            row['calls'].append({'prompt':prompt,'response':result.text,'metadata':result.metadata})
            if result.metadata.get('done_reason')=='length': raise RuntimeError('Truncated response')
            return result.text
        start=time.perf_counter()
        try:
            with patch('core.summarizer.query_llm',side_effect=tracked):
                row['summary']=summarize_transcript(case['text'],model=args.model)
        except Exception as exc:
            row['error']=str(exc)
        row['seconds']=round(time.perf_counter()-start,3)
        report['predictions'].append(row)
        target.write_text(json.dumps(report,indent=2),encoding='utf-8')
        print(case['id'],row['seconds'],row.get('error','completed'),flush=True)
    unload_model(args.model)

if __name__=='__main__': main()
