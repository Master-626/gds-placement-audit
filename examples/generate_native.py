"""Generate original synthetic skewed fill layouts in the installed KLayout version."""
from pathlib import Path
import argparse
import klayout.db as k
from klayout import __version__
CASES=(
    ("skew_a",180000,180000,2500,8000,1600),
    ("skew_b",120000,150000,2000,7000,1500),
    ("orthogonal",140000,160000,2000,7000,0),
)
def generate(out):
    out.mkdir(parents=True,exist_ok=True)
    for name,width,height,half,pitch,skew in CASES:
        path=out/f"{name}.gds"
        if path.exists():raise FileExistsError(path)
        design=k.Layout()
        design.dbu=0.001
        parent=design.create_cell("TEST")
        fill=design.create_cell("FILL")
        footprint=k.Box(-half,-half,half,half)
        fill.shapes(design.layer(2,0)).insert(footprint)
        area=k.Region(k.Box(0,0,width,height))
        parent.shapes(design.layer(1,0)).insert(area)
        parent.fill_region(area,fill.cell_index(),footprint,
                           k.Vector(pitch,skew),k.Vector(skew,pitch),k.Point(0,0))
        design.write(str(path))
    print("Generated with KLayout",__version__)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("out",type=Path);generate(p.parse_args().out)
