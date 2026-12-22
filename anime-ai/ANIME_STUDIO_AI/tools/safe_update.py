"""Apply candidate files only if the tests pass; roll back otherwise.
Usage: python -m tools.safe_update CANDIDATE_DIR
Not a sandbox: tests execute the candidate code, so review it first."""
from __future__ import annotations
import shutil, subprocess, sys, tempfile
from pathlib import Path

PROTECTED = {"tests", "tools", ".github"}

def tests_pass(project: Path) -> bool:
    try:
        return subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"],
                              cwd=project, capture_output=True, timeout=240).returncode == 0
    except subprocess.TimeoutExpired:
        return False

def safe_update(project: Path, candidate: Path, check=tests_pass) -> bool:
    files = [f.relative_to(candidate) for f in candidate.rglob("*") if f.is_file()]
    if not files or any(f.parts[0] in PROTECTED for f in files):
        raise ValueError("التعديل فارغ أو يمس الاختبارات أو أدوات الحماية.")
    with tempfile.TemporaryDirectory() as tmp:
        trial, saved = Path(tmp) / "trial", Path(tmp) / "saved"
        shutil.copytree(project, trial)
        for f in files:
            (trial / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(candidate / f, trial / f)
        if not check(trial):
            return False
        for f in files:
            if (project / f).exists():
                (saved / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(project / f, saved / f)
        ok = False
        try:
            for f in files:
                (project / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(candidate / f, project / f)
            ok = check(project)
        finally:
            if not ok:
                for f in files:
                    if (saved / f).exists():
                        shutil.copy2(saved / f, project / f)
                    else:
                        (project / f).unlink(missing_ok=True)
        return ok

if __name__ == "__main__":
    done = safe_update(Path.cwd(), Path(sys.argv[1]))
    print("تم اعتماد التعديل." if done else "رُفض التعديل؛ المشروع لم يتغير.")
    sys.exit(0 if done else 1)
