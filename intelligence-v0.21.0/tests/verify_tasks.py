import io,json,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import test_tasks
root=Path(__file__).resolve().parents[1]
log=io.StringIO();r=unittest.TextTestRunner(stream=log,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(test_tasks.TaskTests))
(root/'engineering-evidence/task-tests.txt').write_text(log.getvalue(),encoding='utf-8')
summary=dict(passed=r.wasSuccessful(),tests=r.testsRun,failures=len(r.failures),errors=len(r.errors),scope='Disposable synthetic state/source fixtures, injected Broker/CommandEngine effect only, subprocess/socket tripwires')
(root/'engineering-evidence/task-tests.json').write_text(json.dumps(summary,indent=2)+'\n')
print(log.getvalue());print(json.dumps(summary));raise SystemExit(not r.wasSuccessful())
