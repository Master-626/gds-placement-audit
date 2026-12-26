"""Compare newly generated fixture reports with the saved native-version evidence."""
import argparse,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import audit
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("old",type=Path);p.add_argument("new",type=Path)
    a=p.parse_args()
    expected=json.loads((ROOT/"evidence/native-comparison.json").read_text())
    for row in expected:
        n=row["case"]
        assert audit.report(a.old/f"{n}.gds")==row["0.30.12"],n+" old mismatch"
        assert audit.report(a.new/f"{n}.gds")==row["0.30.13"],n+" new mismatch"
    print("Matched all six full reports.")
if __name__=="__main__":main()
