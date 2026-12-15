//! Read actual public exports through rustc metadata and parse reference source
//! through rustc's parser. This tool never generates target code.
#![feature(rustc_private)]
extern crate rustc_ast;
extern crate rustc_driver;
extern crate rustc_hir;
extern crate rustc_interface;
extern crate rustc_middle;
extern crate rustc_span;
use rustc_ast::ast::{self, ItemKind, ModKind, UseTreeKind, VisibilityKind};
use rustc_driver::{Callbacks, Compilation};
use rustc_hir::{def::DefKind, def_id::{DefId, CRATE_DEF_INDEX}};
use rustc_middle::ty::TyCtxt;
use std::collections::HashSet;

fn json(s: &str) -> String {
    let mut out = String::from("\"");
    for c in s.chars() { match c {
        '"' => out.push_str("\\\""), '\\' => out.push_str("\\\\"),
        '\n' => out.push_str("\\n"), '\r' => out.push_str("\\r"), '\t' => out.push_str("\\t"),
        c if c < ' ' => out.push_str(&format!("\\u{:04x}", c as u32)), c => out.push(c),
    }}
    out.push('"'); out
}
fn actual(tcx: TyCtxt<'_>, id: DefId, path: &str, inherited_hidden: bool) {
    let kind = tcx.def_kind(id);
    let loc = tcx.sess.source_map().lookup_char_pos(tcx.def_span(id).lo());
    let hidden = inherited_hidden || tcx.is_doc_hidden(id);
    let signature = if matches!(kind, DefKind::Fn | DefKind::AssocFn) {
        format!("{:?}", tcx.fn_sig(id).instantiate_identity())
    } else { String::new() };
    println!("{{\"record\":\"actual\",\"path\":{},\"kind\":{},\"canonical\":{},\"hidden\":{},\"stability\":{},\"signature\":{},\"source\":{},\"line\":{}}}",
        json(path),json(&format!("{kind:?}")),json(&tcx.def_path_str(id)),hidden,
        json(&format!("{:?}",tcx.lookup_stability(id))),json(&signature),json(&format!("{:?}",loc.file.name)),loc.line);
}
fn associated(tcx: TyCtxt<'_>, id: DefId, path: &str, hidden: bool) {
    let kind = tcx.def_kind(id);
    if matches!(kind, DefKind::Struct | DefKind::Enum | DefKind::Union | DefKind::Trait) {
        let owners = if kind == DefKind::Trait { vec![id] } else { tcx.inherent_impls(id).to_vec() };
        for owner in owners { for item in tcx.associated_items(owner).named_items_in_definition_order() {
            if tcx.visibility(item.def_id).is_public() {
                actual(tcx,item.def_id,&format!("{path}::{}",item.name()),hidden);
            }
        }}
    }
    if kind == DefKind::Enum {
        for variant in tcx.adt_def(id).variants() {
            actual(tcx,variant.def_id,&format!("{path}::{}",variant.name),hidden);
        }
    }
}
fn exports(tcx: TyCtxt<'_>, id: DefId, path: &str, parents: &mut HashSet<DefId>, hidden: bool) {
    if !parents.insert(id) { return; }
    for child in tcx.module_children(id) {
        if !child.vis.is_public() { continue; }
        let path = format!("{path}::{}",child.ident.name);
        let Some(did) = child.res.opt_def_id() else {
            println!("{{\"record\":\"actual\",\"path\":{},\"kind\":\"PrimitiveOrBuiltin\",\"canonical\":{},\"hidden\":{},\"signature\":\"\",\"stability\":\"target builtin\"}}",json(&path),json(&format!("{:?}",child.res)),hidden);
            continue;
        };
        actual(tcx,did,&path,hidden);
        let hidden = hidden || tcx.is_doc_hidden(did);
        if tcx.def_kind(did) == DefKind::Mod { exports(tcx,did,&path,parents,hidden); }
        else { associated(tcx,did,&path,hidden); }
    }
    parents.remove(&id);
}
fn span(compiler: &rustc_interface::interface::Compiler, s: rustc_span::Span) -> String {
    compiler.sess.source_map().span_to_snippet(s).unwrap_or_default()
}
fn attributes(compiler: &rustc_interface::interface::Compiler, attrs: &[ast::Attribute]) -> String {
    fn gates(meta: &ast::MetaItem) -> bool {
        if meta.has_name(rustc_span::sym::cfg) { return true; }
        meta.has_name(rustc_span::sym::cfg_attr) && meta.meta_item_list().is_none_or(|list|
            list.iter().skip(1).any(|m|m.meta_item().is_some_and(gates)))
    }
    attrs.iter().filter(|a|!a.is_doc_comment()).map(|a| {
        let raw=span(compiler,a.span);
        // cfg_attr changing stability/docs/features does not remove the item.
        // Mark only payloads which can introduce an actual cfg gate.
        if !a.has_name(rustc_span::sym::cfg) && a.meta().is_some_and(|m|gates(&m)) {
            format!("#[cfg(__inventory_unexpanded)]\n{raw}")
        } else { raw }
    }).collect::<Vec<_>>().join("\n")
}
fn source_record(path: &str, kind: &str, public: bool, attrs: &str, line: usize) {
    println!("{{\"record\":\"declaration\",\"path\":{},\"kind\":{},\"public\":{},\"attrs\":{},\"line\":{}}}",json(path),json(kind),public,json(attrs),line);
}
fn associated_kind(kind: &ast::AssocItemKind) -> &'static str {
    match kind { ast::AssocItemKind::Fn(..)=>"AssocFn",ast::AssocItemKind::Const(..)=>"AssocConst",ast::AssocItemKind::Type(..)=>"AssocTy",_=>"Other" }
}
fn uses(tree: &ast::UseTree, prefix: &str, module: &str, public: bool, attrs: &str) {
    let part=tree.prefix.segments.iter().map(|s|s.ident.name.to_string()).collect::<Vec<_>>().join("::");
    let path=if prefix.is_empty(){part}else if part.is_empty(){prefix.into()}else{format!("{prefix}::{part}")};
    match &tree.kind {
        UseTreeKind::Nested{items,..} => for item in items { uses(&item.inner,&path,module,public,attrs); },
        UseTreeKind::Simple(alias) => {
            let mut path=path; if path.ends_with("::self"){path.truncate(path.len()-6);}
            let name=alias.map(|i|i.name.to_string()).unwrap_or_else(||path.rsplit("::").next().unwrap_or("").into());
            println!("{{\"record\":\"use\",\"module\":{},\"source\":{},\"alias\":{},\"glob\":false,\"public\":{},\"attrs\":{}}}",json(module),json(&path),json(&name),public,json(attrs));
        }
        UseTreeKind::Glob(_) => println!("{{\"record\":\"use\",\"module\":{},\"source\":{},\"alias\":\"*\",\"glob\":true,\"public\":{},\"attrs\":{}}}",json(module),json(&path),public,json(attrs)),
    }
}
fn source(compiler: &rustc_interface::interface::Compiler, items: &[Box<ast::Item>], module: &str, inherited: &str) {
    for item in items {
        let public=matches!(item.vis.kind,VisibilityKind::Public);
        let attrs=format!("{}\n{}",inherited,attributes(compiler,&item.attrs));
        let line=compiler.sess.source_map().lookup_char_pos(item.span.lo()).line;
        if let ItemKind::Use(tree)=&item.kind {uses(tree,"",module,public,&attrs);continue;}
        if let ItemKind::Impl(imp)=&item.kind {
            if imp.of_trait.is_some(){continue;}
            let name=span(compiler,imp.self_ty.span);
            // Generic self types retain their base path; complex blanket and
            // qualified self types remain explicit unresolved source candidates.
            let name=name.split('<').next().unwrap_or(&name).trim();
            for member in &imp.items {
                if let Some(ident)=member.kind.ident() {
                    let m=matches!(member.vis.kind,VisibilityKind::Public);
                    let a=format!("{}\n{}",attrs,attributes(compiler,&member.attrs));
                    source_record(&format!("{module}::{name}::{}",ident.name),associated_kind(&member.kind),m,&a,compiler.sess.source_map().lookup_char_pos(member.span.lo()).line);
                }
            }
            continue;
        }
        if let ItemKind::MacCall(call)=&item.kind {
            println!("{{\"record\":\"unexpanded_macro\",\"module\":{},\"macro\":{},\"line\":{}}}",json(module),json(&span(compiler,call.path.span)),line);
            continue;
        }
        let Some(ident)=item.kind.ident()else{continue;};
        let path=format!("{module}::{}",ident.name);
        let kind=match &item.kind {
            ItemKind::Mod(..)=>"Mod",ItemKind::Fn(..)=>"Fn",ItemKind::Struct(..)=>"Struct",ItemKind::Enum(..)=>"Enum",
            ItemKind::Union(..)=>"Union",ItemKind::Trait(..)=>"Trait",ItemKind::TyAlias(..)=>"TyAlias",ItemKind::Const(..)=>"Const",
            ItemKind::Static(..)=>"Static",ItemKind::MacroDef(..)=>"Macro",_=>"Other",
        };
        source_record(&path,kind,public,&attrs,line);
        match &item.kind {
            ItemKind::Mod(_,_,ModKind::Loaded(children,..))=>source(compiler,children,&path,&attrs),
            ItemKind::Trait(t)=>for member in &t.items {
                if let Some(ident)=member.kind.ident(){source_record(&format!("{path}::{}",ident.name),associated_kind(&member.kind),true,&format!("{}\n{}",attrs,attributes(compiler,&member.attrs)),line);}
            },
            ItemKind::Enum(_,_,def)=>for variant in &def.variants {source_record(&format!("{path}::{}",variant.ident.name),"Variant",true,&attrs,line);},
            _=>{}
        }
    }
}
struct Inventory {namespace:Option<String>}
impl Callbacks for Inventory {
    fn after_crate_root_parsing(&mut self,compiler:&rustc_interface::interface::Compiler,krate:&mut ast::Crate)->Compilation {
        if let Some(namespace)=&self.namespace {source(compiler,&krate.items,namespace,&attributes(compiler,&krate.attrs));Compilation::Stop}else{Compilation::Continue}
    }
    fn after_analysis<'tcx>(&mut self,_:&rustc_interface::interface::Compiler,tcx:TyCtxt<'tcx>)->Compilation {
        let requested=std::env::var("COCO_API_CRATES").unwrap_or_else(|_|"std,core,alloc".into());
        for &c in tcx.crates(()) {let name=tcx.crate_name(c);if requested.split(',').any(|wanted|wanted==name.as_str()) {exports(tcx,DefId{krate:c,index:CRATE_DEF_INDEX},name.as_str(),&mut HashSet::new(),false);}}
        Compilation::Stop
    }
}
fn main(){
    let args:Vec<String>=std::env::args().collect();
    rustc_driver::compiler_entrypoint(&args,&mut Inventory{namespace:std::env::var("COCO_API_SOURCE_NAMESPACE").ok()});
}
