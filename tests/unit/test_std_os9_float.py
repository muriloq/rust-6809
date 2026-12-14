import ctypes,math,random,struct,subprocess,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]

class Compare(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();lib=Path(cls.temp.name)/'compare.so'
        subprocess.run(['cc','-shared','-fPIC','-O2','-fsanitize=undefined','-fno-sanitize-recover=all',str(ROOT/'runtime/std_os9_float.c'),'-o',str(lib)],check=True)
        cls.lib=ctypes.CDLL(str(lib));cls.compare=cls.lib.coco_std_fp_compare
        cls.compare.argtypes=[ctypes.c_void_p,ctypes.c_void_p,ctypes.c_uint];cls.compare.restype=ctypes.c_int

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def check(self,a,b,n):
        aa=ctypes.create_string_buffer(b'\xa5'+a.to_bytes(n,'big')+b'\x5a');bb=ctypes.create_string_buffer(b'\xa5'+b.to_bytes(n,'big')+b'\x5a')
        before=(aa.raw,bb.raw);result=self.compare(ctypes.addressof(aa)+1,ctypes.addressof(bb)+1,n)
        self.assertEqual((aa.raw,bb.raw),before);return result

    def test_explicit_edges(self):
        for n,one,sign,infinity,qnan in [(4,0x3f800000,1<<31,0x7f800000,0x7fc00001),(8,0x3ff0000000000000,1<<63,0x7ff0000000000000,0x7ff8000000000001)]:
            for a,b,want in [(0,sign,0),(one,0,1),(one|sign,0,-1),(infinity,one,1),(infinity|sign,one|sign,-1),(1,0,1),(qnan,one,2),(0,qnan,2),(infinity,infinity,0)]:
                self.assertEqual(self.check(a,b,n),want)

    def test_deterministic_host_comparison(self):
        rng=random.Random(6809)
        for n,fmt in ((4,'>f'),(8,'>d')):
            for _ in range(1000):
                a,b=rng.getrandbits(n*8),rng.getrandbits(n*8)
                x,y=struct.unpack(fmt,a.to_bytes(n,'big'))[0],struct.unpack(fmt,b.to_bytes(n,'big'))[0]
                expected=2 if math.isnan(x)or math.isnan(y) else (1 if x>y else -1 if x<y else 0)
                self.assertEqual(self.check(a,b,n),expected)
