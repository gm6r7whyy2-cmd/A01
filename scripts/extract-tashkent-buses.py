import argparse
import json
import re
from pathlib import Path
import osmium

parser = argparse.ArgumentParser(description='Extract the Toshkent bus routes from an Uzbekistan OSM PBF.')
parser.add_argument('extract', type=Path)
parser.add_argument('date', help='Date of the Geofabrik extract')
args = parser.parse_args()
source = args.extract
target = Path(__file__).resolve().parents[1] / 'src/hermes_personal_agent/desktop/tashkent-buses.js'

class Relations(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.routes = {}
        self.ways = set()
        self.stops = set()

    def relation(self, relation):
        tags = relation.tags
        ref = tags.get('ref', '')
        if tags.get('route') != 'bus' or not re.fullmatch(r'\d{1,3}[a-zA-ZА-Яа-я]?', ref):
            return
        ways = [member.ref for member in relation.members if member.type == 'w' and not member.role.startswith(('stop','platform'))]
        stops = [member.ref for member in relation.members if member.type == 'n' and member.role.startswith(('stop','platform'))]
        if not ways:
            return
        self.routes[relation.id] = (ref, tags.get('from',''), tags.get('to',''), ways, stops)
        self.ways.update(ways)
        self.stops.update(stops)


class Geometry(osmium.SimpleHandler):
    def __init__(self, routes):
        super().__init__()
        self.routes=routes
        self.ways={}
        self.stops={}

    def node(self,node):
        if node.id in self.routes.stops and node.location.valid():
            name=node.tags.get('name:uz') or node.tags.get('name') or ''
            if name:
                self.stops[node.id]=[name,round(node.location.lon,5),round(node.location.lat,5)]

    def way(self,way):
        if way.id in self.routes.ways:
            self.ways[way.id]=[[round(n.lon,5),round(n.lat,5)] for n in way.nodes if n.location.valid()]


def simplify(path, tolerance=.000045):
    if len(path)<3:
        return path
    ax,ay=path[0]
    bx,by=path[-1]
    dx,dy=bx-ax,by-ay
    length=dx*dx+dy*dy or 1
    best,index=tolerance*tolerance,0
    for i,(x,y) in enumerate(path[1:-1],1):
        t=max(0,min(1,((x-ax)*dx+(y-ay)*dy)/length))
        distance=(x-ax-t*dx)**2+(y-ay-t*dy)**2
        if distance>best:
            best,index=distance,i
    if not index:
        return [path[0],path[-1]]
    return simplify(path[:index+1],tolerance)[:-1]+simplify(path[index:],tolerance)


relations=Relations()
relations.apply_file(source)
geometry=Geometry(relations)
geometry.apply_file(source,locations=True,idx='sparse_mem_array')
data=[]
for key,(ref,origin,destination,ways,stops) in relations.routes.items():
    segments=[geometry.ways[w] for w in ways if len(geometry.ways.get(w,[]))>1]
    points=[point for segment in segments for point in segment]
    if not points or not any(69.16<=x<=69.41 and 41.22<=y<=41.41 for x,y in points):
        continue
    # Keep disconnected ways separate. Reverse a way only when it meets the previous endpoint.
    paths=[]
    for segment in segments:
        if paths and paths[-1][-1] in (segment[0],segment[-1]):
            if paths[-1][-1]==segment[-1]:
                segment=list(reversed(segment))
            paths[-1].extend(segment[1:])
        else:
            paths.append(segment)
    stations=[geometry.stops[s] for s in stops if s in geometry.stops]
    if not origin and stations:
        origin=stations[0][0]
    if not destination and stations:
        destination=stations[-1][0]
    data.append(dict(id=str(key),ref=ref,origin=origin,destination=destination,paths=[simplify(path) for path in paths],stops=stations))
data.sort(key=lambda row:(int(re.match(r'\d+',row['ref'])[0]),row['ref'],row['origin'],row['id']))
if not data:
    raise ValueError('The extract contains no Toshkent bus routes')
print(len(data),'direction records',len({r['ref'] for r in data}),'routes')
print([(r['ref'],r['origin'],r['destination']) for r in data[:10]])
notice=f'// © OpenStreetMap contributors, ODbL 1.0. Extracted from Geofabrik Uzbekistan {args.date}.\n'
target.write_text(notice+'const tashkentBusRoutes='+json.dumps(data,ensure_ascii=False,separators=(',',':'))+';\n',encoding='utf-8')
