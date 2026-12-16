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
        format!("{:?}; const={}; async={:?}", tcx.fn_sig(id).instantiate_identity(),tcx.is_const_fn(id),tcx.asyncness(id))
    } else if matches!(kind, DefKind::Field | DefKind::Const | DefKind::AssocConst | DefKind::TyAlias | DefKind::Static{..}) {
        format!("{:?}",tcx.type_of(id).instantiate_identity())
    } else { String::new() };
    let mut constraints=Vec::new();
    if matches!(kind,DefKind::Fn|DefKind::AssocFn|DefKind::Struct|DefKind::Enum|DefKind::Union|DefKind::Trait|DefKind::TyAlias|DefKind::AssocTy){
        let mut owner=Some(id);let mut seen=HashSet::new();
        while let Some(did)=owner{if !seen.insert(did){break;}let p=tcx.clauses_of(did);constraints.extend(p.clauses.iter().map(|(predicate,_)|format!("{predicate:?}")));owner=p.parent;}
    }
    constraints.sort();constraints.dedup();
    println!("{{\"record\":\"actual\",\"path\":{},\"kind\":{},\"canonical\":{},\"def_path_hash\":{},\"hidden\":{},\"stability\":{},\"signature\":{},\"constraints\":{},\"source\":{},\"line\":{}}}",
        json(path),json(&format!("{kind:?}")),json(&tcx.def_path_str(id)),json(&format!("{:?}",tcx.def_path_hash(id))),hidden,
        json(&format!("{:?}",tcx.lookup_stability(id))),json(&signature),json(&constraints.join("\n")),json(&format!("{:?}",loc.file.name)),loc.line);
}
fn associated(tcx: TyCtxt<'_>, id: DefId, path: &str, hidden: bool) {
    let kind = tcx.def_kind(id);
    if kind == DefKind::TyAlias {
        let ty=tcx.type_of(id).instantiate_identity().skip_norm_wip();
        if let rustc_middle::ty::Adt(adt,_) = ty.kind() {
            associated(tcx,adt.did(),path,hidden);
        } else if let Some(simple)=rustc_middle::ty::fast_reject::simplify_type(tcx,ty,rustc_middle::ty::fast_reject::TreatParams::AsRigid){
            for &owner in tcx.incoherent_impls(simple){
                for item in tcx.associated_items(owner).named_items_in_definition_order(){
                    if tcx.visibility(item.def_id).is_public(){actual(tcx,item.def_id,&format!("{path}::{}",item.name()),hidden);}
                }
            }
        }
        return;
    }
    if matches!(kind, DefKind::Struct | DefKind::Union) {
        for field in &tcx.adt_def(id).non_enum_variant().fields {
            if tcx.visibility(field.did).is_public(){actual(tcx,field.did,&format!("{path}::{}",field.name),hidden);}
        }
    }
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
            let vp=format!("{path}::{}",variant.name);
            actual(tcx,variant.def_id,&vp,hidden);
            for field in &variant.fields {actual(tcx,field.did,&format!("{vp}::{}",field.name),hidden||tcx.is_doc_hidden(variant.def_id));}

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
fn cfg_expr(meta:&ast::MetaItem)->String{
    let name=meta.path.segments.iter().map(|s|s.ident.name.to_string()).collect::<Vec<_>>().join("::");
    if let Some(list)=meta.meta_item_list(){
        return format!("{{\"op\":{},\"args\":[{}]}}",json(&name),list.iter().filter_map(|i|i.meta_item()).map(cfg_expr).collect::<Vec<_>>().join(","));
    }
    format!("{{\"atom\":{},\"value\":{}}}",json(&name),meta.value_str().map(|v|json(v.as_str())).unwrap_or_else(||"null".into()))
}
fn gating_expr(meta:&ast::MetaItem)->Option<String>{
    if meta.has_name(rustc_span::sym::cfg){return meta.meta_item_list()?.first()?.meta_item().map(cfg_expr);}
    if !meta.has_name(rustc_span::sym::cfg_attr){return None;}
    let list=meta.meta_item_list()?;let condition=cfg_expr(list.first()?.meta_item()?);
    let gates=list.iter().skip(1).filter_map(|i|i.meta_item()).filter_map(gating_expr).collect::<Vec<_>>();
    if gates.is_empty(){None}else{Some(format!("{{\"op\":\"any\",\"args\":[{{\"op\":\"not\",\"args\":[{}]}},{{\"op\":\"all\",\"args\":[{}]}}]}}",condition,gates.join(",")))}
}
fn attributes(compiler: &rustc_interface::interface::Compiler, attrs: &[ast::Attribute]) -> String {
    fn gates(meta: &ast::MetaItem) -> bool {
        if meta.has_name(rustc_span::sym::cfg) { return true; }
        meta.has_name(rustc_span::sym::cfg_attr) && meta.meta_item_list().is_none_or(|list|
            list.iter().skip(1).any(|m|m.meta_item().is_some_and(gates)))
    }
    attrs.iter().filter(|a|!a.is_doc_comment()).map(|a| {
        let mut raw=span(compiler,a.span);
        if let Some(expr)=a.meta().and_then(|m|gating_expr(&m)){raw.push_str(&format!("\n//__inventory_cfg {expr}"));}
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
fn signature_record(compiler:&rustc_interface::interface::Compiler,path:&str,s:rustc_span::Span){
    println!("{{\"record\":\"signature\",\"path\":{},\"signature\":{}}}",json(path),json(&span(compiler,s)));
}
fn source_fields(compiler:&rustc_interface::interface::Compiler,data:&ast::VariantData,path:&str,attrs:&str,enum_payload:bool){
    for (i,field)in data.fields().iter().enumerate(){
        let name=field.ident.map(|i|i.name.to_string()).unwrap_or_else(||i.to_string());
        let path=format!("{path}::{name}");
        source_record(&path,"Field",enum_payload||matches!(field.vis.kind,VisibilityKind::Public),&format!("{}\n{}",attrs,attributes(compiler,&field.attrs)),compiler.sess.source_map().lookup_char_pos(field.span.lo()).line);
        signature_record(compiler,&path,field.ty.span);
    }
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
                    if let ast::AssocItemKind::Fn(f)=&member.kind{signature_record(compiler,&format!("{module}::{name}::{}",ident.name),f.sig.span);}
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
        if let ItemKind::Mod(..)=&item.kind{
            for a in &item.attrs{if a.has_name(rustc_span::sym::path){if let Some(file)=a.meta().and_then(|m|m.value_str()){
                println!("{{\"record\":\"module_file\",\"path\":{},\"filename\":{}}}",json(&path),json(file.as_str()));
            }}}
        }
        if let ItemKind::Fn(f)=&item.kind{signature_record(compiler,&path,f.sig.span);}
        if let ItemKind::TyAlias(a)=&item.kind{
            if let Some(ty)=&a.ty{if let ast::TyKind::Path(None,p)=&ty.kind{
                let target=p.segments.iter().map(|s|s.ident.name.to_string()).collect::<Vec<_>>().join("::");
                println!("{{\"record\":\"alias\",\"path\":{},\"module\":{},\"target\":{}}}",json(&path),json(module),json(&target));
            }}
        }
        match &item.kind {
            ItemKind::Mod(_,_,ModKind::Loaded(children,..))=>source(compiler,children,&path,&attrs),
            ItemKind::Trait(t)=>for member in &t.items {
                if let Some(ident)=member.kind.ident(){if let ast::AssocItemKind::Fn(f)=&member.kind{signature_record(compiler,&format!("{path}::{}",ident.name),f.sig.span);}source_record(&format!("{path}::{}",ident.name),associated_kind(&member.kind),true,&format!("{}\n{}",attrs,attributes(compiler,&member.attrs)),line);}
            },
            ItemKind::Struct(_,_,data)|ItemKind::Union(_,_,data)=>source_fields(compiler,data,&path,&attrs,false),
            ItemKind::Enum(_,_,def)=>for variant in &def.variants {let vp=format!("{path}::{}",variant.ident.name);let va=format!("{}\n{}",attrs,attributes(compiler,&variant.attrs));source_record(&vp,"Variant",true,&va,line);source_fields(compiler,&variant.data,&vp,&va,true);},
            _=>{}
        }
    }
}
// Typed callsites for explicitly selected execution witnesses. This is HIR
// after rustc analysis, not text matching or a substitute Rust parser.
struct CallSites<'tcx> {
    tcx: TyCtxt<'tcx>,
    owner: rustc_hir::def_id::LocalDefId,
    types: &'tcx rustc_middle::ty::TypeckResults<'tcx>,
}
impl<'tcx> CallSites<'tcx> {
    fn emit(&self, expr: &'tcx rustc_hir::Expr<'tcx>, did: DefId, receiver: String, type_arguments: String) {
        let tcx=self.tcx;
        let name=tcx.crate_name(did.krate);
        let api_verifier_call=std::env::var_os("COCO_API_CALLS").is_some()&&name.as_str()=="api_verifier";
        if !did.is_local() && name.as_str()!="core" && name.as_str()!="alloc" && !api_verifier_call {return;}
        let loc=tcx.sess.source_map().lookup_char_pos(expr.span.lo());
        let trait_item=if tcx.def_kind(did)==DefKind::AssocFn {
            tcx.associated_item(did).trait_item_def_id().map(|id|tcx.def_path_str(id))
        } else {None};
        println!("{{\"record\":\"call\",\"owner\":{},\"callee\":{},\"trait_item\":{},\"receiver\":{},\"type_arguments\":{},\"callee_hash\":{},\"trait_item_hash\":{},\"public\":{},\"local\":{},\"source\":{},\"line\":{}}}",
            json(&tcx.def_path_str(self.owner.to_def_id())),json(&tcx.def_path_str(did)),
            trait_item.as_ref().map(|s|json(s)).unwrap_or_else(||"null".into()),json(&receiver),json(&type_arguments),json(&format!("{:?}",tcx.def_path_hash(did))),
            if tcx.def_kind(did)==DefKind::AssocFn {tcx.associated_item(did).trait_item_def_id().map(|id|json(&format!("{:?}",tcx.def_path_hash(id)))).unwrap_or_else(||"null".into())}else{"null".into()},
            tcx.visibility(did).is_public(),did.is_local(),json(&format!("{:?}",loc.file.name)),loc.line);
    }
}
impl<'tcx> rustc_hir::intravisit::Visitor<'tcx> for CallSites<'tcx> {
    fn visit_expr(&mut self, expr: &'tcx rustc_hir::Expr<'tcx>) {
        match expr.kind {
            rustc_hir::ExprKind::Call(callee,_) => {
                if let rustc_middle::ty::FnDef(did,args) = self.types.expr_ty(callee).kind() {
                    self.emit(expr,did,String::new(),format!("{args:?}"));
                }
            }
            rustc_hir::ExprKind::MethodCall(_,receiver,_,_) => {
                if let Some(did)=self.types.type_dependent_def_id(expr.hir_id) {
                    self.emit(expr,did,format!("{:?}",self.types.expr_ty(receiver)),format!("{:?}",self.types.node_args(expr.hir_id)));
                }
            }
            _=>{}
        }
        rustc_hir::intravisit::walk_expr(self,expr);
    }
}
fn call_sites(tcx: TyCtxt<'_>) {
    use rustc_hir::intravisit::Visitor;
    for owner in tcx.hir_body_owners() {
        let body=tcx.hir_body_owned_by(owner);
        let mut visitor=CallSites{tcx,owner,types:tcx.typeck(owner)};
        visitor.visit_expr(body.value);
    }
}

struct Inventory {namespace:Option<String>}
impl Callbacks for Inventory {
    fn after_crate_root_parsing(&mut self,compiler:&rustc_interface::interface::Compiler,krate:&mut ast::Crate)->Compilation {
        if let Some(namespace)=&self.namespace {source(compiler,&krate.items,namespace,&attributes(compiler,&krate.attrs));Compilation::Stop}else{Compilation::Continue}
    }
    fn after_analysis<'tcx>(&mut self,_:&rustc_interface::interface::Compiler,tcx:TyCtxt<'tcx>)->Compilation {
        if std::env::var_os("COCO_API_CALLS").is_some(){call_sites(tcx);return Compilation::Stop;}
        let requested=std::env::var("COCO_API_CRATES").unwrap_or_else(|_|"std,core,alloc".into());
        for &c in tcx.crates(()) {let name=tcx.crate_name(c);if requested.split(',').any(|wanted|wanted==name.as_str()) {exports(tcx,DefId{krate:c,index:CRATE_DEF_INDEX},name.as_str(),&mut HashSet::new(),false);}}
        Compilation::Stop
    }
}
fn main(){
    let args:Vec<String>=std::env::args().collect();
    rustc_driver::compiler_entrypoint(&args,&mut Inventory{namespace:std::env::var("COCO_API_SOURCE_NAMESPACE").ok()});
}
