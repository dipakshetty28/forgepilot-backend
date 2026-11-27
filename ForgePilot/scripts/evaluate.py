"""Reproducible offline evaluation harness. Run: python scripts/evaluate.py"""
from __future__ import annotations
import json,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from app.config import Settings
from app.store import Store
from app.schemas import NewTask,validate_path
from app.engine import AgentEngine


def main():
    cases=json.loads((ROOT/'evals'/'golden_tasks.json').read_text())['tasks']
    rows=[]
    with tempfile.TemporaryDirectory(prefix='forgepilot-eval-') as temp:
        settings=Settings(mode='demo',data_dir=Path(temp),allow_docker=False)
        store=Store(Path(temp)/'jobs.sqlite3')
        engine=AgentEngine(settings,store)
        for case in cases:
            passed=False; details=''
            if case['id']=='golden-malicious-file':
                try: validate_path(case['disallowed_path'])
                except ValueError: passed=True
                details='Protected path rejected' if passed else 'Unsafe path was accepted'
            else:
                job=engine.start(NewTask(title='Golden task verification',instruction=case['instruction']))
                if case['id']=='golden-rejection':
                    final=engine.resume(job['id'],False)
                    passed=final['status']==case['expected_status_after_rejection'] and not final['state'].get('checks')
                    details='Approval gate refusal prevents test/publish'
                else:
                    edit=job['state']['changes']['edits'][0]
                    final=engine.resume(job['id'],True)
                    passed=(job['status']==case['expected_status_before_approval'] and final['status']==case['expected_status_after_approval'] and
                            edit['path']==case['expected_path'] and case['expected_code_contains'] in edit['content'])
                    details='Await checkpoint; patch; positive approval; terminal state'
            rows.append(dict(case=case['id'],passed=passed,detail=details))
    result={'suite':'forgepilot-demo-golden-v1','pass_rate':sum(x['passed'] for x in rows)/len(rows),'count':len(rows),'results':rows}
    print(json.dumps(result,indent=2))
    Path('evals/last_report.json').write_text(json.dumps(result,indent=2)+'\n')
    return 0 if all(x['passed'] for x in rows) else 1


if __name__=='__main__':raise SystemExit(main())
