import math
from pathlib import Path
import tempfile
import unittest
import subprocess,sys,json
import gdstk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import audit

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'a.gds'
        self.lib=gdstk.Library(unit=1e-6,precision=1e-9)
        self.top=self.lib.new_cell('TOP')
        self.a=self.lib.new_cell('A')
        self.b=self.lib.new_cell('B')
        self.a.add(gdstk.rectangle((0,0),(2,1)))
        self.b.add(gdstk.rectangle((0,0),(2,1)))
    def save(self): self.lib.write_gds(self.path)
    def cli(self,expected):
        p=subprocess.run([sys.executable,audit.__file__,str(self.path)],capture_output=True,text=True)
        self.assertEqual(p.returncode,expected,p.stdout+p.stderr)
        return json.loads(p.stdout)
    def test_empty_refs(self):
        self.save()
        self.assertEqual(self.cli(0)['expanded_placements'],0)
    def test_sref_duplicate(self):
        self.top.add(gdstk.Reference(self.a,(1,2)),gdstk.Reference(self.a,(1,2)))
        self.save()
        self.assertEqual(self.cli(1)['extra_placements'],1)
    def test_unique(self):
        self.top.add(gdstk.Reference(self.a,(1,2)),gdstk.Reference(self.a,(2,1)))
        self.save();self.cli(0)
    def test_mixed_sref_aref(self):
        self.top.add(gdstk.Reference(self.a,columns=3,rows=2,spacing=(10,10)),gdstk.Reference(self.a,(10,10)))
        self.save()
        r=self.cli(1);self.assertEqual((r['expanded_placements'],r['unique_placements']),(7,6))
    def test_overlapping_arrays(self):
        self.top.add(gdstk.Reference(self.a,columns=3,rows=2,spacing=(10,10)),
                     gdstk.Reference(self.a,(20,0),columns=2,rows=2,spacing=(10,10)))
        self.save();r=self.cli(1)
        self.assertEqual((r['extra_placements'],r['unique_placements']),(2,8))
    def test_different_child(self):
        self.top.add(gdstk.Reference(self.a),gdstk.Reference(self.b))
        self.save(); self.cli(0)
    def test_different_parent(self):
        self.top.add(gdstk.Reference(self.a))
        self.b.add(gdstk.Reference(self.a))
        self.save();self.cli(0)
    def test_different_rotation(self):
        self.top.add(gdstk.Reference(self.a),gdstk.Reference(self.a,rotation=math.pi/2))
        self.save(); self.cli(0)
    def test_different_mirror(self):
        self.top.add(gdstk.Reference(self.a),gdstk.Reference(self.a,x_reflection=True))
        self.save(); self.cli(0)
    def test_rotated_array(self):
        self.top.add(gdstk.Reference(self.a,rotation=math.pi/2,columns=3,rows=2,spacing=(10,10)),
                     gdstk.Reference(self.a,(0,10),rotation=math.pi/2))
        self.save();r=self.cli(1);self.assertEqual(r['extra_placements'],1)
    def test_negative(self):
        self.top.add(gdstk.Reference(self.a,(-10.125,-3.001)),gdstk.Reference(self.a,(-10.125,-3.001)))
        self.save()
        self.assertEqual(self.cli(1)['duplicate_examples'][0]['x_dbu'],-10125)
    def test_props_not_compared(self):
        a=gdstk.Reference(self.a);b=gdstk.Reference(self.a)
        a.set_gds_property(1,'foo');b.set_gds_property(1,'bar')
        self.top.add(a,b);self.save(); self.cli(1)
    def test_nonorthogonal(self):
        self.top.add(gdstk.Reference(self.a,rotation=0.1));self.save();self.cli(2)
    def test_magnified(self):
        self.top.add(gdstk.Reference(self.a,magnification=2));self.save();self.cli(2)
    def test_absolute_flags(self):
        self.top.add(gdstk.Reference(self.a,rotation=math.pi/2));self.save()
        data=bytearray(self.path.read_bytes())
        at=data.find(b"\x00\x06\x1a\x01")
        if at<0: self.fail("Missing STRANS fixture")
        data[at+5]|=2
        self.path.write_bytes(data)
        self.cli(2)
    def test_truncated(self):
        self.top.add(gdstk.Reference(self.a));self.save()
        self.path.write_bytes(self.path.read_bytes()[:-1]);self.cli(2)
    def test_trailing_padding(self):
        self.top.add(gdstk.Reference(self.a));self.save()
        self.path.write_bytes(self.path.read_bytes()+b"\x00"*4);self.cli(0)
    def test_missing_file(self): self.cli(2)
    def test_bad_file(self):
        self.path.write_bytes(b'invalid');self.cli(2)
    def test_unresolved(self):
        self.top.add(gdstk.Reference('MISSING'));self.save();self.cli(2)
    def test_budget(self):
        self.top.add(gdstk.Reference(self.a,columns=20,rows=20,spacing=(1,1)));self.save()
        with self.assertRaises(audit.AuditError):audit.placements(self.path,100)
    def test_key_digest_same(self):
        self.top.add(gdstk.Reference(self.a),gdstk.Reference(self.a,(1,0)));self.save()
        h=audit.report(self.path)['unique_placements_sha256']
        self.top.add(gdstk.Reference(self.a));self.save()
        self.assertEqual(h,audit.report(self.path)['unique_placements_sha256'])

if __name__=='__main__':unittest.main()
