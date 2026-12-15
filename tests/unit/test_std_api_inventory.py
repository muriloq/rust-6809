"""Resolver behavior, independent of the pinned compiler's text formatting."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tools'))
from std_api_inventory import absolute, classify, namespace, reference_exports

def decl(path, kind='Fn', public=True, attrs=''):
    return dict(record='declaration',path=path,kind=kind,public=public,attrs=attrs)
def use(module, source, alias='*', glob=True):
    return dict(record='use',module=module,source=source,alias=alias,glob=glob,public=True,attrs='')

class ApiInventory(unittest.TestCase):
    def test_macro_is_not_evidence_that_a_module_exists(self):
        # CoCo exports env! but not std::env::args. Rust permits panic! and
        # the panic module at the same spelling, in distinct namespaces.
        self.assertNotEqual(namespace('Macro(MacroKinds(1))'),namespace('Mod'))
        self.assertNotEqual(namespace('Ctor(Struct, Const)'),namespace('Struct'))
        self.assertEqual(namespace('AssocFn'),'value')

    def test_alias_exposes_type_and_method_through_private_module(self):
        rows=[decl('std::private','Mod',False),decl('std::private::T','Struct'),
              decl('std::private::T::new'),decl('std::private::T::secret',public=False),
              use('std','self::private::T','Alias',False)]
        found,unresolved=reference_exports(rows,[])
        self.assertEqual(set(found),{'std::Alias','std::Alias::new'})
        self.assertFalse(unresolved)

    def test_glob_from_external_metadata_and_hidden_filter(self):
        external=[dict(path='core::mem',kind='Mod',hidden=False),
                  dict(path='core::mem::swap',kind='Fn',hidden=False),
                  dict(path='core::mem::internal',kind='Fn',hidden=True)]
        found,_=reference_exports([use('std','core::mem')],external)
        self.assertEqual(set(found),{'std::swap'})

    def test_cycles_and_unknown_reexports_are_explicit(self):
        rows=[decl('std::m','Mod'),use('std::m','crate::m','again',False),
              use('std','self::macro_module','Generated',False),use('std','self::unknown')]
        found,unresolved=reference_exports(rows,[])
        self.assertIn('std::m::again',found)
        self.assertEqual(len(unresolved),2)
        self.assertEqual(classify('std::Generated',found['std::Generated'],{},'os9',[])[0],'UNRESOLVED_REFERENCE')

    def test_presence_never_implies_execution_and_policy_is_separate(self):
        actual={'std::io::pipe':[{}]}
        self.assertEqual(classify('std::io::pipe',[],actual,'os9',[])[0],'DECLARED')
        rules=[dict(prefix='std::io::pipe',targets=['os9'],status='UNSUPPORTED',reason='No pipe driver',evidence='runtime/example')]
        self.assertEqual(classify('std::io::pipe',[],actual,'os9',rules)[0],'UNSUPPORTED')

    def test_conditional_missing_and_hidden_source(self):
        self.assertEqual(classify('std::x',[decl('std::x',attrs='#[cfg(unix)]')],{},'os9',[])[0],'CONDITIONAL_NOT_EXPORTED')
        self.assertEqual(classify('std::x',[decl('std::x',attrs='#[cfg_attr(test, allow(dead_code))]')],{},'os9',[])[0],'NOT_EXPORTED')
        found,_=reference_exports([decl('std::hidden',attrs='#[doc(hidden)]')],[])
        self.assertFalse(found)
        self.assertEqual(absolute('std::m::n','super::super::item'),'std::item')
