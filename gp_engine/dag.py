from __future__ import annotations
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from .models import TaskPlan

class DAGError(ValueError): pass

class DAGScheduler:
    def __init__(self,max_workers=3): self.max_workers=max(1,max_workers)
    def waves(self,plan:TaskPlan):
        nodes={t.id:t for t in plan.tasks}
        if len(nodes)!=len(plan.tasks): raise DAGError("Duplicate task ID")
        degree={t.id:0 for t in plan.tasks}; deps=defaultdict(list)
        for t in plan.tasks:
            for d in t.depends_on:
                if d not in nodes or d==t.id: raise DAGError("Unknown or self dependency")
                degree[t.id]+=1; deps[d].append(t.id)
        ready=deque(sorted(k for k,v in degree.items() if v==0)); result=[]; visited=0
        while ready:
            wave=list(ready); ready.clear(); result.append([nodes[i] for i in wave]); visited+=len(wave)
            for i in wave:
                for nxt in deps[i]:
                    degree[nxt]-=1
                    if degree[nxt]==0: ready.append(nxt)
        if visited!=len(nodes): raise DAGError("Task DAG contains a cycle")
        return result

    def execute(self,plan:TaskPlan,runner):
        states={}; failed=set()
        for wave in self.waves(plan):
            runnable=[]
            for task in wave:
                blocked=[d for d in task.depends_on if d in failed]
                if blocked:
                    failed.add(task.id); states[task.id]={"status":"SKIPPED","detail":"upstream failed"}
                else: runnable.append(task)
            with ThreadPoolExecutor(max_workers=min(self.max_workers,len(runnable))) as pool:
                futures={pool.submit(runner,t):t for t in runnable}
                for future in as_completed(futures):
                    task=futures[future]
                    try: future.result(); states[task.id]={"status":"COMPLETED","detail":""}
                    except Exception as exc: failed.add(task.id); states[task.id]={"status":"FAILED","detail":str(exc)}
        return states
