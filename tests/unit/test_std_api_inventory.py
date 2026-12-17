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

class CompatibilityGates(unittest.TestCase):
    def test_signature_change_removal_and_addition(self):
        from api_inventory_compare import fingerprint,compare
        old=fingerprint([dict(path='std::f',kind='Fn',signature='fn(u16)->u16',hidden=False)],namespace)
        new=fingerprint([dict(path='std::f',kind='Fn',signature='fn(u16)->u8',hidden=False)],namespace)
        self.assertEqual(compare(old,new)['changed'],['std::f|value'])
        self.assertEqual(compare(old,{})['removed'],['std::f|value'])
        self.assertEqual(compare({},old)['added'],['std::f|value'])
        self.assertFalse(compare(old,old)['changed'])

    def test_transitive_reexports_and_type_alias_members(self):
        rows=[decl('std::private','Mod',False),decl('std::private::Original','Struct'),decl('std::private::Original::get','AssocFn'),
              use('std::private','self::Original','Renamed',False),use('std','self::private::Renamed','Public',False),
              decl('std::Alias','TyAlias'),dict(record='alias',path='std::Alias',module='std',target='private::Original')]
        refs,unresolved=reference_exports(rows,[])
        self.assertIn('std::Public::get',refs)
        self.assertIn('std::Alias::get',refs)
        self.assertFalse(unresolved)

    def test_signature_syntax_is_not_type_equivalence(self):
        from api_inventory_compare import normalize_source_signature
        self.assertEqual(normalize_source_signature('fn x(a:u8) -> u16'),normalize_source_signature('fn x(a: u8)->u16'))
        self.assertNotEqual(normalize_source_signature('fn x(a:Byte)'),normalize_source_signature('fn x(a:u8)'))

class TargetCfg(unittest.TestCase):
    def test_target_conditions_and_unknown_library_features(self):
        from api_inventory_compare import eval_cfg
        cfg={('target_os','os9'),('target_pointer_width','16')}
        atom=lambda name,value=None:dict(atom=name,value=value)
        self.assertTrue(eval_cfg(atom('target_os','os9'),cfg))
        self.assertFalse(eval_cfg(atom('target_os','linux'),cfg))
        self.assertIsNone(eval_cfg(atom('feature','backtrace'),cfg))
        self.assertFalse(eval_cfg(dict(op='all',args=[atom('target_os','linux'),atom('feature','x')]),cfg))
        self.assertTrue(eval_cfg(dict(op='any',args=[atom('target_os','os9'),atom('feature','x')]),cfg))
        self.assertTrue(eval_cfg(dict(op='not',args=[atom('windows')]),cfg))

    def test_excluded_target_is_distinct_from_missing_api(self):
        attrs='#[cfg(unix)]\n//__inventory_cfg {"atom":"unix","value":null}'
        self.assertEqual(classify('std::x',[decl('std::x',attrs=attrs)],{},'os9',[],set())[0],'TARGET_NOT_APPLICABLE')
        self.assertEqual(classify('std::x',[decl('std::x',attrs=attrs)],{},'os9',[],{('unix',None)})[0],'NOT_EXPORTED')

class BaselineCommand(unittest.TestCase):
    def test_comparison_cannot_overwrite_its_own_oracle(self):
        import subprocess,tempfile
        root=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory()as folder:
            out=Path(folder)/'result';baseline=Path(folder)/'baseline.json';baseline.write_text('original')
            run=subprocess.run([sys.executable,str(root/'tools/std_api_inventory.py'),'--output',str(out),'--baseline',str(baseline),'--write-baseline',str(baseline)],capture_output=True,text=True)
            self.assertEqual(run.returncode,2);self.assertIn('mutually exclusive',run.stderr)
            self.assertEqual(baseline.read_text(),'original');self.assertFalse(out.exists())

class StableMetadata(unittest.TestCase):
 def test_private_indices_do_not_change_public_signatures(self):
  from api_inventory_compare import normalize_metadata
  old="fn(&'^0.Named(DefId(2:4934 ~ std[2fee]::fs::{impl#2}::read::'_)) File)->u16"
  new=old.replace('2:4934','9:9999').replace('impl#2','impl#3')
  self.assertEqual(normalize_metadata(old),normalize_metadata(new))
  for changed in [new.replace('u16','u8'),new.replace("'^0","'^1"),new.replace('File','Other')]:self.assertNotEqual(normalize_metadata(old),normalize_metadata(changed))
 def test_constraints_keep_real_trait_bounds(self):
  from api_inventory_compare import fingerprint,compare
  row=dict(path='std::f',kind='Fn',signature='fn(T)',constraints='T: Clone')
  self.assertEqual(compare(fingerprint([row],namespace),fingerprint([{**row,'constraints':'T: Copy'}],namespace))['changed'],['std::f|value'])
