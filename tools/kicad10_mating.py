# Drone stack: FC J1/J2 <-> Frame J5/J6 and FC P1/P2 <-> Qwiic deck J1/J2, pin position and net per pin. Run via tools/kicad10_checks.sh.
import pcbnew
R="/work/KiCad-Designs/Drone_1S_Pico2W/"
fr=pcbnew.LoadBoard(R+"Frame/Drone_1S_Frame.kicad_pcb"); fc=pcbnew.LoadBoard(R+"FC/Drone_1S_FC.kicad_pcb"); dk=pcbnew.LoadBoard(R+"QwiicDeck/Drone_1S_QwiicDeck.kicad_pcb")
mm=pcbnew.ToMM
def pads(b,ref):
    fp=b.FindFootprintByReference(ref)
    return fp, {p.GetNumber():(round(mm(p.GetPosition().x),3),round(mm(p.GetPosition().y),3),p.GetNetname()) for p in fp.Pads() if p.GetNumber()}
for (ba,ra,na),(bb,rb,nb) in [((fc,"J1","FC"),(fr,"J5","Frame")),((fc,"J2","FC"),(fr,"J6","Frame")),((fc,"P1","FC"),(dk,"J1","Deck")),((fc,"P2","FC"),(dk,"J2","Deck"))]:
    fa,a=pads(ba,ra); fb,b=pads(bb,rb)
    print(f"== {na} {ra} ({'B' if fa.IsFlipped() else 'F'}, {fa.GetFPIDAsString()}) <-> {nb} {rb} ({'B' if fb.IsFlipped() else 'F'})")
    for n in sorted(a,key=int):
        print(f"  {n:>2} {na}:{a[n][2]:14} @({a[n][0]:7.2f},{a[n][1]:7.2f})   {nb}:{b[n][2]:14} @({b[n][0]:7.2f},{b[n][1]:7.2f})  dx={b[n][0]-a[n][0]:+.2f} dy={b[n][1]-a[n][1]:+.2f}")
