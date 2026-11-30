# Schematic<->PCB pad-net parity for every board, net names normalised (leading "/" stripped). Run via tools/kicad10_checks.sh.
import pcbnew,re,sys,glob
from collections import defaultdict
B=[("Pico_Alvik_Adapter/Pico_Alvik_Adapter"),"PicoBalancer/PicoBalancer","Drone_1S_Pico2W/FC/Drone_1S_FC","Drone_1S_Pico2W/Frame/Drone_1S_Frame","Drone_1S_Pico2W/QwiicDeck/Drone_1S_QwiicDeck"]
def parse_net(fn):
    s=open(fn).read(); m={}
    for net in re.finditer(r'\(net \(code "?\d+"?\) \(name "([^"]*)"\)(.*?)\n\s*\)\)?(?=\n\s*\(net |\n\s*\)\s*\n\s*\)\s*$)',s,re.S):
        pass
    # simple tokenizer approach
    s=re.sub(r'\s+',' ',s)
    for blk in s.split('(net (code')[1:]:
        name=re.search(r'\(name "([^"]*)"\)',blk).group(1)
        for r,p in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)',blk): m[(r,p)]=name
    return m
norm=lambda n:"" if (n.startswith("unconnected-") or n=="") else n.lstrip("/")
for b in B:
    n=b.split('/')[-1]; sch=parse_net(f"/work/out/{n}.net")
    brd=pcbnew.LoadBoard(f"/work/KiCad-Designs/{b}.kicad_pcb")
    pcb={}
    for fp in brd.GetFootprints():
        for pad in fp.Pads():
            if pad.GetNumber()=="" : continue
            k=(fp.GetReference(),pad.GetNumber()); nn=norm(pad.GetNetname())
            if k in pcb and pcb[k]!=nn: pcb[k]=pcb[k]+"|"+nn
            else: pcb[k]=nn
    issues=[]
    # map: each sch net should map to exactly one pcb net
    s2p=defaultdict(set); p2s=defaultdict(set)
    for k,v in sch.items():
        sv=norm(v)
        if k not in pcb: issues.append(f"missing on PCB: {k} ({v})"); continue
        if sv and sv!=pcb[k]: issues.append(f"{k}: sch {sv} pcb {pcb[k]}")
        if not sv and pcb[k]: issues.append(f"{k}: sch unconnected, pcb {pcb[k]}")
    for k,v in pcb.items():
        if k not in sch and v: issues.append(f"PCB-only pad with net: {k} {v}")
    refs_sch={r for r,_ in sch}; refs_pcb={fp.GetReference() for fp in brd.GetFootprints()}
    print(f"== {n}: sch pads {len(sch)}, pcb pads {len(pcb)}; PCB-only refs {sorted(refs_pcb-refs_sch)}; sch-only refs {sorted(refs_sch-refs_pcb)}")
    for i in issues[:30]: print("  ",i)
    print("   issues:",len(issues))
