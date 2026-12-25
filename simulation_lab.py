"""Isolated CLI and shared subprocess runner for the FIFP laboratory."""
import argparse, csv, json, os, subprocess, sys, tempfile, time, uuid
from pathlib import Path
from threading import Event

REGIONS={"ALL":"Mundo FIFP","JHT":"Johto","KNT":"Kanto","HON":"Hoenn","SIN":"Sinnoh","TES":"Teselia","KAL":"Kalos","ALO":"Alola","GAL":"Galar","PAL":"Paldea"}

def validate(region,seasons,runs,seed,web=False):
    if region not in REGIONS or not 1<=seasons<=50 or not 1<=runs<=10 or not 0<=seed<=2147483637:
        raise ValueError("Región, temporadas (1–50), repeticiones (1–10) o semilla inválidas")
    if web and ((region=="ALL" and (seasons>2 or runs!=1)) or (region!="ALL" and (seasons>20 or runs>3 or seasons*runs>20))):
        raise ValueError("Límite web: mundo 2 temporadas/1 repetición; regional 20 temporadas, 3 repeticiones y máximo 20 cursos acumulados")
    return dict(region=region,seasons=seasons,runs=runs,seed=seed)

def read_json(path,default):
    try:return json.loads(path.read_text(encoding="utf-8"))
    except (OSError,ValueError):return default

def directory_bytes(root):
    total=0
    for path in root.iterdir():
        try:
            if path.is_file():total+=path.stat().st_size
        except FileNotFoundError:
            # A worker can replace a temporary file during this scan.
            continue
    return total

def execute(config,output,notify=lambda **kw:None,stop=None,timeout=3600,max_bytes=2*1024**3,keep_db=False):
    output=Path(output).resolve()
    output.mkdir(parents=True,exist_ok=True)
    stop=stop or Event()
    report={"config":config,"runs":[],"status":"running"}
    begin=time.monotonic()
    for i in range(config["runs"]):
        if stop.is_set():report["status"]="cancelled";break
        with tempfile.TemporaryDirectory(prefix="fifp-lab-",dir=output) as scratch:
            root=Path(scratch).resolve()
            env={**os.environ,"PYTHONHASHSEED":str(config["seed"]+i),"PYTHONIOENCODING":"utf-8","PYTHONUTF8":"1","FOOTBALL_DB_URL":"sqlite:///"+str(root/"world.sqlite")}
            error=None
            last_count=0
            with (root/"worker.log").open("wb") as log:
                p=subprocess.Popen([sys.executable,str(Path(__file__).with_name("simulation_worker.py").resolve()),str(root),config["region"],str(config["seasons"]),str(config["seed"]+i)],cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
                try:
                    while p.poll() is None:
                        progress=read_json(root/"progress.json",{})
                        notify(run=i+1,progress=progress)
                        partial=read_json(root/"report.json",[])
                        if len(partial)!=last_count:
                            last_count=len(partial)
                            notify(report={**report,"runs":report["runs"]+[{"seed":config["seed"]+i,"seasons":partial,"status":"running"}]})
                        if stop.is_set():error="cancelled"
                        elif time.monotonic()-begin>timeout:error="timeout"
                        elif directory_bytes(root)>max_bytes:error="disk_limit"
                        if error:
                            p.terminate()
                            try:p.wait(timeout=5)
                            except subprocess.TimeoutExpired:p.kill();p.wait()
                            break
                        time.sleep(.5)
                finally:
                    if p.poll() is None:p.kill();p.wait()
            rows=read_json(root/"report.json",[])
            if not error and (p.returncode!=0 or len(rows)!=config["seasons"]):error="worker_error"
            run={"seed":config["seed"]+i,"seasons":rows,"status":error or "completed"}
            if error=="worker_error":
                run["error"]=(root/"worker.log").read_text(encoding="utf-8",errors="replace")[-4000:]
            if keep_db and (root/"world.sqlite").exists():
                import shutil
                target=output/f"run-{i+1}.sqlite"
                shutil.copy2(root/"world.sqlite",target)
                run["database"]=target.name
            report["runs"].append(run)
            report["status"]=error or "completed"
            notify(report=report)
            if error:break
    report["elapsed_seconds"]=round(time.monotonic()-begin,1)
    (output/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    (output/"categories.csv").write_text(csv_text(report),encoding="utf-8-sig")
    return report

def csv_text(report):
    import io
    out=io.StringIO()
    fields=["run","seed","year","region","gender","division","teams","cash_sum","cash_mean","cash_median","negative","income","wages","expenses","wage_ratio","transfer_income","transfer_cost","bank_debt","bank_draw","bank_principal","bank_interest","capital_expenditure","facility_cost","expected_revenue","payroll_budget","transfer_budget","cash_reserve","cash_to_income","top3_cash_share","dividends","operating_shocks","owner_funding","attendance","home_games","average_attendance"]
    writer=csv.DictWriter(out,fieldnames=fields)
    writer.writeheader()
    for n,run in enumerate(report["runs"],1):
        for s in run["seasons"]:
            for c in s["categories"]:writer.writerow(dict(run=n,seed=run["seed"],year=s["year"],**c))
    return out.getvalue()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--region",choices=REGIONS,default="ALL")
    p.add_argument("--seasons",type=int,default=5)
    p.add_argument("--runs",type=int,default=1)
    p.add_argument("--seed",type=int,default=2026)
    p.add_argument("--output",type=Path,default=Path("benchmarks/results"))
    p.add_argument("--keep-db",action="store_true")
    p.add_argument("--timeout",type=int,default=14400,help="Segundos máximos del experimento")
    p.add_argument("--disk-gb",type=int,default=12)
    args=p.parse_args()
    try:config=validate(args.region,args.seasons,args.runs,args.seed)
    except ValueError as e:p.error(str(e))
    if args.timeout<1 or args.disk_gb<1:p.error("Los límites deben ser positivos")
    dest=args.output/uuid.uuid4().hex
    last=None
    def progress(**kw):
        nonlocal last
        if "progress" in kw:
            msg=f"Repetición {kw['run']} · {kw['progress'].get('year','')} · {kw['progress'].get('phase','Preparando')}"
            if msg!=last:print(msg,flush=True);last=msg
    result=execute(config,dest,progress,timeout=args.timeout,max_bytes=args.disk_gb*1024**3,keep_db=args.keep_db)
    print(f"{result['status']} · {dest.resolve()}")
    return int(result["status"]!="completed")

if __name__=="__main__":sys.exit(main())
