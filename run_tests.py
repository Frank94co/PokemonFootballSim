"""Run suites in separate interpreters so API fixtures never share a database."""
import subprocess
import sys
from pathlib import Path

def main():
    root=Path(__file__).resolve().parent
    modules=sys.argv[1:] or [p.stem for p in sorted(root.glob("test_*.py"))]
    failed=[]
    for name in modules:
        print(f"\n=== {name} ===",flush=True)
        if subprocess.call([sys.executable,"-m","unittest",name],cwd=root):
            failed.append(name)
    print(f"\n{len(modules)-len(failed)}/{len(modules)} módulos correctos.",flush=True)
    if failed:print("Fallaron:",", ".join(failed),flush=True)
    return bool(failed)

if __name__=="__main__":sys.exit(main())
