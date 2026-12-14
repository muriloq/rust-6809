import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from coco import Remote,RunnerError

def packet(body):return b'$'+body+b'#'+f'{sum(body)&255:02x}'.encode()
class Wire:
 def __init__(self,data,fragment):self.data=data;self.fragment=fragment;self.sent=[];self.calls=0
 def recv(self,size):
  self.calls+=1
  n=min(size,self.fragment);result=self.data[:n];self.data=self.data[n:];return result
 def sendall(self,data):self.sent.append(data)
def remote(data,fragment):
 r=Remote.__new__(Remote);r.sock=Wire(data,fragment);r._rx=b'';r._rx_offset=0;return r
class GDBPackets(unittest.TestCase):
 def test_fragmented_escaped_rle_and_coalesced_packets(self):
  body=b'a* '+b'}'+bytes([ord('#')^32])+b'}'+bytes([ord('}')^32])+b'}'+bytes([ord('$')^32])
  for fragment in [1,2,3,7,4096]:
   r=remote(b'+'+packet(body)+packet(b'S05'),fragment)
   self.assertEqual(r.response(),'aaaa#}$');self.assertEqual(r.response(),'S05');self.assertEqual(r.sock.sent,[b'+',b'+'])
   if fragment==4096:self.assertLessEqual(r.sock.calls,2,'coalesced packets must not require recv per wire byte')
 def test_bad_checksum_is_rejected_even_when_followed_by_valid_packet(self):
  r=remote(b'$wrong#00'+packet(b'OK'),4096)
  with self.assertRaisesRegex(RunnerError,'checksum mismatch'):r.response()
  self.assertEqual(r.sock.sent,[b'-']);self.assertEqual(r.response(),'OK')
 def test_disconnect_mid_packet_is_not_completion(self):
  r=remote(b'$incomplete',3)
  with self.assertRaisesRegex(RunnerError,'disconnected'):r.response()
