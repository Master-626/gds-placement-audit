"""Read-only parent-local GDSII placement multiplicity audit."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys
import struct
import warnings
import gdstk

MAX_PLACEMENTS = 1_000_000
MAX_FILE_BYTES = 256 * 1024 * 1024
class AuditError(ValueError):
    pass

def require(ok, message):
    if not ok:
        raise AuditError(message)

def dbu_round(x, units):
    v = x * units
    require(math.isfinite(v), "Non-finite coordinate")
    rounded = round(v)
    # Numerical roundoff must be much smaller than a database unit.
    require(abs(v - rounded) <= 1e-5, "Off-grid placement unsupported")
    require(-(2**31) <= rounded < 2**31, "Placement outside signed 32-bit DBU")
    return rounded

def rotation_index(value):
    turns = math.remainder(value, 2*math.pi) / (math.pi/2)
    k = round(turns)
    require(abs(turns-k) <= 1e-10, "Non-orthogonal rotation unsupported")
    return k % 4

def key_hash(keys):
    # Parent/child strings are JSON-escaped. Unique-key digest is order independent.
    encoded = json.dumps(sorted(keys), ensure_ascii=True, separators=(",",":"))
    return hashlib.sha256(encoded.encode("utf8")).hexdigest()

def raw_ref_counts(path):
    """Independent framing/count cross-check; not a general GDS parser."""
    counts = Counter()
    expanded = 0
    reference = None
    colrow = None
    endlib = False
    names = set()
    with path.open("rb") as f:
        while True:
            header=f.read(4)
            if not header:
                break
            require(len(header)==4, "Truncated GDS record header")
            length, typ, dtype=struct.unpack(">HBB",header)
            require(length>=4 and length%2==0, "Malformed GDS record length")
            data=f.read(length-4)
            require(len(data)==length-4, "Truncated GDS record payload")
            if typ==0x06:  # STRNAME
                name=data.rstrip(b"\0")
                require(bool(name) and name not in names, "Missing or repeated GDS structure name")
                names.add(name)
            elif typ in (0x0A,0x0B):  # SREF, AREF
                require(reference is None, "Nested GDS reference record")
                reference=typ; colrow=None
                counts["sref" if typ==0x0A else "aref"]+=1
            elif reference is not None and typ==0x1A: # STRANS
                require(len(data)==2 and struct.unpack(">H",data)[0] & 0x7FFF==0,
                        "Absolute or reserved GDS transformation flag unsupported")
            elif reference is not None and typ==0x13: # COLROW
                require(reference==0x0B and colrow is None and len(data)==4,
                        "Unexpected GDS array dimensions")
                colrow=struct.unpack(">hh",data)
                require(all(v>0 for v in colrow), "Nonpositive GDS array dimension")
            elif typ==0x11 and reference is not None: # ENDEL
                require(reference==0x0A or colrow is not None, "Missing GDS array dimensions")
                expanded+=1 if reference==0x0A else colrow[0]*colrow[1]
                reference=None
            elif typ==0x04: # ENDLIB
                require(reference is None and length==4, "Incomplete GDS reference")
                require(not any(f.read()), "Unexpected payload after GDS ENDLIB")
                endlib=True
                break
    require(endlib and bool(names),"Missing GDS ENDLIB or structure names")
    return counts["sref"]+counts["aref"],expanded
def placements(path: Path, max_placements=MAX_PLACEMENTS):
    require(path.is_file() and 0 < path.stat().st_size <= MAX_FILE_BYTES,
            "Expected a nonempty GDS file <=256 MiB")
    with path.open("rb") as f:
        require(f.read(4) == b"\x00\x06\x00\x02", "Not a GDSII HEADER record")
    require(1 <= max_placements <= MAX_PLACEMENTS, "Invalid expansion limit")
    expected_refs, expected_expanded = raw_ref_counts(path)
    require(expected_expanded <= max_placements, "Placement expansion limit exceeded")
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        lib=gdstk.read_gds(str(path))
    require(bool(lib.cells), "No cell definitions")
    require(math.isfinite(lib.unit) and math.isfinite(lib.precision) and
            lib.unit>0 and lib.precision>0, "Invalid library units")
    units=lib.unit/lib.precision
    names=[cell.name for cell in lib.cells]
    require(len(names)==len(set(names)), "Duplicate cell names unsupported")
    names=set(names)
    require(any(isinstance(c,gdstk.Cell) for c in lib.top_level()), "No top-level cell")
    counts = Counter()
    refs = expanded = 0
    for parent in lib.cells:
        for ref in parent.references:
            refs+=1
            child=ref.cell
            require(isinstance(child,gdstk.Cell) and child.name in names,
                    "Unresolved or unsupported cell reference")
            require(math.isfinite(ref.magnification) and ref.magnification==1.0,
                    "Non-unit reference magnification unsupported")
            k=rotation_index(ref.rotation)
            size=ref.repetition.size or 1
            expanded+=size
            require(expanded <= max_placements, "Placement expansion limit exceeded")
            offsets=ref.repetition.get_offsets() if ref.repetition.size else [(0,0)]
            require(len(offsets)==size, "Unexpected repetition size")
            for offset in offsets:
                x=dbu_round(ref.origin[0]+offset[0], units)
                y=dbu_round(ref.origin[1]+offset[1], units)
                counts[(parent.name,child.name,x,y,k,bool(ref.x_reflection))]+=1
    require(refs==expected_refs and expanded==expected_expanded,
            "GDS record counts differ from decoded placements")
    return lib.precision,refs,counts

def report(path):
    precision,refs,counts=placements(path)
    total=sum(counts.values())
    groups=[(key,n) for key,n in counts.items() if n>1]
    result={
        "schema_version":1,
        "scope":"parent-local named cell references; unit scale, orthogonal transforms; properties not compared",
        "dbu_meters":precision,
        "reference_records":refs,
        "expanded_placements":total,
        "unique_placements":len(counts),
        "extra_placements":total-len(counts),
        "duplicate_coordinate_groups":len(groups),
        "unique_placements_sha256":key_hash(counts),
        "duplicate_examples":[{"parent":key[0],"child":key[1],"x_dbu":key[2],"y_dbu":key[3],
                               "rotation_degrees":key[4]*90,"x_reflection":key[5],"multiplicity":n}
                              for key,n in sorted(groups)[:20]],
        "examples_limit":20
    }
    return result

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("gds", type=Path)
    args=p.parse_args(argv)
    try:
        r=report(args.gds)
    except Exception as e:
        print(json.dumps({"schema_version":1,"status":"invalid_or_unsupported","error":str(e)},indent=2))
        return 2
    print(json.dumps(r,indent=2))
    return int(r["extra_placements"]>0)
if __name__=="__main__":
    sys.exit(main())
