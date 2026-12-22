"""Internal child process. Never import api until the isolated DB is selected."""
import json, os, random, sys, time
from pathlib import Path
from threading import Lock

def atomic(path, data):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
    tmp.replace(path)

def main(directory, region, seasons, seed):
    directory=Path(directory).resolve()
    db=directory/"world.sqlite"
    if db.exists():raise RuntimeError("La base del laboratorio debe ser nueva")
    os.environ["FOOTBALL_DB_URL"]="sqlite:///"+str(db)
    random.seed(seed)
    import api
    from fastapi import BackgroundTasks
    from global_simulation import GlobalJob, initialize, domestic, close_course
    from models import get_session
    from simulation_metrics import snapshot
    # Historical seed modules initialize the global random generator on import.
    random.seed(seed)
    results=[]
    started=time.monotonic()
    for index in range(seasons):
        year=2025+index
        def progress(phase,done=0,total=1):
            atomic(directory/"progress.json",dict(year=year,season=index+1,seasons=seasons,phase=phase,done=done,total=total))
        progress("Preparación")
        if region=="ALL":
            class Job(GlobalJob):
                def update(self,**changes):
                    super().update(**changes)
                    if "phase" in changes:
                        state=self.snapshot()
                        progress(changes["phase"],state["done"],state["total"])
            job=Job(api.engine,api,Lock())
            bg=BackgroundTasks()
            job.start(year,seed+index,bg)
            task=bg.tasks[0]
            task.func(*task.args,**task.kwargs)
            if job.snapshot()["status"]!="completed":raise RuntimeError(job.snapshot()["error"])
        else:
            initialize(api.engine,region,year)
            genders=("M",) if region=="ALO" else ("M","F")
            for j,g in enumerate(genders):
                progress("Competiciones "+g,j,2*len(genders))
                domestic(api.engine,api,region,g,year,lambda msg:progress(g+" · "+msg,j,2*len(genders)))
            for j,g in enumerate(genders):
                progress("Cierre "+g,len(genders)+j,2*len(genders))
                close_course(api.engine,region,g,year)
        progress("Calculando indicadores")
        with get_session(api.engine) as s: results.append(snapshot(s,year))
        results[-1]["elapsed_seconds"]=round(time.monotonic()-started,2)
        atomic(directory/"report.json",results)
        progress("Curso completado",1,1)

if __name__=="__main__":
    main(sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]))
