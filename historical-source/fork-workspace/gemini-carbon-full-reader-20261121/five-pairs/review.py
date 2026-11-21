from pathlib import Path
import sys,re
root=Path('review/reasoning-study-2026-11-19/carbon-replays/fixed-bin-pairs')
sys.path.insert(0,str(root.resolve()))
from score import route_record
for f in sorted(root.glob('trial-*/output.txt')):
 if sys.argv[1:] and f.parent.name not in sys.argv[1:]: continue
 s=f.read_text();lines=s.splitlines()
 print(f.parent.name,route_record(f.parent))
 for i,line in enumerate(lines,1):
    if (line.startswith('#') or re.search('bound|absolute|relax|minimum possible|necessarily|30\.8|31\.0|4\.2|attain|enumerat|certif|rearrangement|lower limit|at least',line,re.I)) and not re.match(r'^\|',line):
        print(i,line[:850])
