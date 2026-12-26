"""Check that the merged fill mask does not change (KLayout 0.30.13)."""
import argparse
import json
from pathlib import Path
import klayout.db as k
def inspect(path):
    l=k.Layout();l.read(str(path))
    region=k.Region(l.top_cell().begin_shapes_rec(l.layer(2,0))).merged()
    return l.dbu,region
def run(old,new):
    out=[]
    for name in ("skew_a","skew_b","orthogonal"):
        a,ar=inspect(old/f"{name}.gds")
        b,br=inspect(new/f"{name}.gds")
        if a!=b:raise ValueError("Different DBU")
        xor=ar^br
        out.append({"case":name,"old_merged_area_dbu2":ar.area(),"new_merged_area_dbu2":br.area(),
                    "xor_area_dbu2":xor.area(),"xor_empty":xor.is_empty()})
    if not all(x["xor_empty"] for x in out):raise ValueError("Merged geometry changed")
    print(json.dumps(out,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("old",type=Path);p.add_argument("new",type=Path)
    a=p.parse_args();run(a.old,a.new)
