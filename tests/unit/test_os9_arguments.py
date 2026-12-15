import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from test_std_os9 import process_arguments
class ArgumentTransport(unittest.TestCase):
 def test_native_parameter_words_are_explicit_and_bounded(self):
  self.assertEqual(process_arguments({}),[])
  self.assertEqual(process_arguments({'args':['alpha','Z9']}),['alpha','Z9'])
  for value in ['alpha',None,{},[1],[''],['two words'],['quote"'],['slash\\'],['line\r'],['x'*97]]:
   with self.subTest(value=value),self.assertRaises(ValueError):process_arguments({'args':value})
