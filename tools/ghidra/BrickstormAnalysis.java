// Export traced-PC-seeded disassembly and function ownership for a raw DECB image.
// @category CoCo
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.SourceType;
import java.nio.file.*;
import java.io.*;
import java.util.*;

public class BrickstormAnalysis extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        Path root = Paths.get(args[0]);
        Listing listing = currentProgram.getListing();
        for (String line : Files.readAllLines(root.resolve("symbols.tsv"))) {
            String[] f = line.split("\t");
            Address a = toAddr(Long.parseLong(f[0],16));
            if (!currentProgram.getMemory().contains(a)) continue;
            String name = f[2].replaceAll("[^A-Za-z0-9_]", "_");
            try { createLabel(a, name, true); } catch (Exception e) { println(e.toString()); }
            if (f[3].equals("code")) {
                disassemble(a);
                if (getFunctionAt(a)==null) {
                    try { createFunction(a,name); } catch (Exception e) { println(e.toString()); }
                }
            }
        }
        Map<Long,Long> pcs = new TreeMap<>();
        for (String line : Files.readAllLines(root.resolve("pcs.tsv"))) {
            String[] f=line.split("\t");
            long pc=Long.parseLong(f[0],16); pcs.put(pc,Long.parseLong(f[1]));
            Address a=toAddr(pc);
            if (currentProgram.getMemory().contains(a)) disassemble(a);
        }
        analyzeChanges(currentProgram);
        try (PrintWriter out=new PrintWriter(root.resolve("listing.tsv").toFile());
             PrintWriter functions=new PrintWriter(root.resolve("functions.tsv").toFile());
             PrintWriter trace=new PrintWriter(root.resolve("trace-ownership.tsv").toFile())) {
            out.println("address\tbytes\tinstruction\tfunction");
            InstructionIterator it=listing.getInstructions(true);
            while(it.hasNext()) {
                Instruction i=it.next(); Function fn=getFunctionContaining(i.getAddress());
                out.println(i.getAddress()+"\t"+HexFormat.of().formatHex(i.getBytes())+"\t"+i+"\t"+(fn==null?"":fn.getName()));
            }
            functions.println("entry\tbody_bytes\tname");
            FunctionIterator fi=currentProgram.getFunctionManager().getFunctions(true);
            while(fi.hasNext()) { Function f=fi.next(); functions.println(f.getEntryPoint()+"\t"+f.getBody().getNumAddresses()+"\t"+f.getName()); }
            trace.println("pc\tinstructions\tfunction\tdisassembled");
            for (Map.Entry<Long,Long> e:pcs.entrySet()) {
                Address a=toAddr(e.getKey()); Function f=getFunctionContaining(a);
                trace.println(a+"\t"+e.getValue()+"\t"+(f==null?"UNMATCHED":f.getName())+"\t"+(listing.getInstructionAt(a)!=null));
            }
        }
    }
}
