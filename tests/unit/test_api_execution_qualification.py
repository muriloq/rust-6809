import copy
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'tools'))
from no_std_api_vectors import MODELS, bits_values, digest
from no_std_api_coverage import reachable_calls, bind_calls, qualify_exports, audit_evidence
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]

class VectorTests(unittest.TestCase):
    def test_explicit_vectors_match_independent_models(self):
        specs=json.loads((ROOT/'tests/no_std_api_execution.json').read_text())
        self.assertEqual({s['id']for s in specs},set(MODELS))
        for spec in specs:
            for v in spec['vectors']:
                with self.subTest(case=spec['id'],inputs=v['input']):
                    self.assertEqual(MODELS[spec['id']](*v['input']),v['expected'])
    def test_hand_overflow_flags(self):
        self.assertEqual(bits_values(65535,1,0)[:6],[0,1,65534,0,65535,0])
        self.assertEqual(bits_values(0,1,0)[:6],[1,0,65535,1,0,0])
        self.assertEqual(bits_values(32768,2,0)[:6],[32770,0,32766,0,0,1])
    def test_zero_bit_counts(self):
        self.assertEqual(bits_values(0,0,0)[8:],[16,16,0])
    def test_hand_empty_iterator(self):
        self.assertEqual(MODELS['combo_api_iterators'](0,0,0),0)
    def test_hand_niche_and_drop(self):
        self.assertEqual(MODELS['combo_api_enum_niches'](0,0,0),0)
        self.assertEqual(MODELS['combo_api_uninit_drop'](0,0,0),4)
        self.assertEqual(MODELS['combo_api_packed_aggregate'](0,0,0),0)
    def test_memory_zero_preserves_canaries(self):
        self.assertEqual(MODELS['combo_api_intrinsics_memory'](0,0,0),digest([0xa55a]+[0]*8+[0x5aa5]))

class CoverageTests(unittest.TestCase):
    def call(self,owner,callee,local=False,public=True):
        return dict(owner=owner,callee=callee,local=local,public=public,callee_hash='h',trait_item_hash=None)
    def test_unreachable_and_private_calls_excluded(self):
        calls=[self.call('run','exercise',True),self.call('exercise','core::mem::swap'),
               self.call('dead','alloc::vec::Vec::push'),self.call('exercise','core::private',public=False)]
        self.assertEqual([c['callee']for c in reachable_calls(calls,['run'])],['core::mem::swap'])
    def test_exact_binding_rejects_family_inference(self):
        call=self.call('run','alloc::vec::Vec::new')
        with self.assertRaises(ValueError):bind_calls([call],[dict(callee='alloc::vec::Vec::push',witness='value assertion')])
    def test_witness_required(self):
        with self.assertRaises(ValueError):bind_calls([self.call('run','f')],[dict(callee='f')])
    def test_def_identity_resolves_alias_without_prefix(self):
        call=self.call('run','alloc::collections::btree::map::BTreeMap::insert')
        exports=[dict(path='alloc::collections::BTreeMap::insert',def_path_hash='h'),dict(path='alloc::collections::BTreeMap::remove',def_path_hash='other')]
        self.assertEqual(set(qualify_exports(exports,[call])),{'alloc::collections::BTreeMap::insert'})
    def test_trait_identity_is_bounded_to_receiver(self):
        call=dict(self.call('run','core::clone::Clone::clone'),receiver='alloc::string::String')
        bound=bind_calls([call],[dict(callee=call['callee'],witness='compare every UTF8 byte')])
        self.assertEqual(bound[0]['receiver'],'alloc::string::String')

    def test_specialized_aliases_do_not_qualify_other_types(self):
        call=dict(self.call('run','core::num::NonZero::<T>::new'),export_paths=['core::num::NonZeroU16::new'])
        exports=[dict(path='core::num::NonZeroU16::new',def_path_hash='h'),dict(path='core::num::NonZeroU32::new',def_path_hash='h')]
        self.assertEqual(set(qualify_exports(exports,[call])),{'core::num::NonZeroU16::new'})

    def test_raw_evidence_rejects_changed_binary(self):
        row=dict(id='bounded',profile='hdbdos',opt='0',evidence='/tmp/run/decb/bounded/O0',binary_sha256='original')
        evidence=dict(cases=[row],source_sha256={'case.rs':'source'})
        changed=dict(row,binary_sha256='changed')
        with patch('no_std_api_coverage.audit_smoke',return_value=([changed],{'case.rs':'source'},1,0)):
            with self.assertRaises(ValueError):audit_evidence(evidence,[dict(id='bounded')])
    def test_raw_evidence_rejects_changed_source(self):
        row=dict(id='bounded',profile='hdbdos',opt='0',evidence='/tmp/run/decb/bounded/O0',binary_sha256='binary')
        evidence=dict(cases=[row],source_sha256={'case.rs':'original'})
        with patch('no_std_api_coverage.audit_smoke',return_value=([row],{'case.rs':'changed'},1,0)):
            with self.assertRaises(ValueError):audit_evidence(evidence,[dict(id='bounded')])
