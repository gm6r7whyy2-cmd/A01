(() => {
  const panel=document.querySelector('.atlas-panel'), surface=$('#mobility'), canvas=$('#mob-canvas');
  const ctx=canvas.getContext('2d'), network=$('#mob-network'), object=$('#mob-object'), toggle=$('#mob-view');
  const source=$('#mob-source'), metrics=$('#mob-readout'), liveMap=$('#tashkent-live');
  const providerLinks=[liveMap,$('#tashkent-provider'),$('#tashkent-3tm')];
  const routes={'#E53E3E':['Chilonzor','#ff8876'],'#0000fe':['O‘zbekiston','#70b7ff'],
    '#38A169':['Yunusobod','#65e3ac'],'#D69E2E':['Yer usti halqa','#ffd372']};
  const regionNames=['Toshkent','Samarqand','Olmaota','Bishkek','Dushanbe','Istanbul','London','New York','Singapore'];
  const history=new Map(), aircraft=new Map();
  let mode='atlas', camera='cabin', chosenLine='', selection='', region='all', transit='tashkent';
  let cityBuses=[], cityState='loading';
  let cityMap=null, cityRequest=0, routeChoices=[], buses=[], status='', picks=[], tileRequest=0, reportRequest=0, nextUpdate=0, busy=false;
  const time=at=>Number.isFinite(Date.parse(at))?new Date(at).toLocaleTimeString('uz-UZ',{hour:'2-digit',minute:'2-digit'}):'—';
  const age=at=>(Date.now()-Date.parse(at))/1000;
  const rowTime=(at,limit)=>age(at)>limit?'Eski kuzatuv · '+time(at):time(at);
  const d2r=Math.PI/180, clip=(n,lo,hi)=>Math.max(lo,Math.min(hi,n));
  const option=(v,name)=>new Option(name,v);
  function options(select,entries,value){
    const token=JSON.stringify(entries);
    if(select.dataset.options!==token){
      select.replaceChildren(...entries.map(([v,name])=>option(v,name)));
      select.dataset.options=token;
    }
    select.value=value;
  }
  function record(row){
    const points=history.get(row.id)||[], last=points.at(-1);
    if(!Number.isFinite(Date.parse(row.at)))return;
    if(!last || (Date.parse(row.at)>Date.parse(last.at) && (row.lat!==last.lat || row.lon!==last.lon)))points.push(row);
    history.set(row.id,points.filter(p=>age(p.at)<3600).slice(-90));
    if(history.size>220)history.delete(history.keys().next().value);
  }
  function ingest(rows){
    for(const row of rows){
      const old=aircraft.get(row.id);
      if(!old || Date.parse(row.at)>=Date.parse(old.at)){aircraft.set(row.id,row);record(row);}
    }
    for(const [id,row] of aircraft)if(age(row.at)>900)aircraft.delete(id);
  }
  function flightList(){
    return [...aircraft.values()].filter(r=>age(r.at)<900 && (region==='all' || r.place===region));
  }
  function labels(entries){
    metrics.replaceChildren(...entries.map(([label,value])=>{
      const cell=document.createElement('span'),tag=document.createElement('small'),strong=document.createElement('strong');
      tag.textContent=label;strong.textContent=value;cell.append(tag,strong);return cell;
    }));
  }
  function update(){
    if(mode==='atlas')return;
    for(const link of providerLinks)link.hidden=mode!=='transit'||transit!=='tashkent';
    let list,entries;
    if(mode==='cockpit'){
      options(network,[['all','Barcha hududlar'],...regionNames.map(n=>[n,n])],region);
      list=flightList();entries=list.map(r=>[r.id,r.title+' · '+r.place]);
    }else{
      options(network,[['tashkent','Toshkent · avtobus'],['metro','Toshkent · metro'],['bus','Boston · 1-avtobus']],transit);
      if(transit==='tashkent'){
        entries=[['','Avtobus yoki yo‘nalishni tanlang'],
          ...cityBuses.map(row=>[row.id,[row.route,'Avtobus '+row.label,row.destination].filter(Boolean).join(' · ')]),
          ...tashkentBusRoutes.map(row=>[row.id,routeTitle(row)])];
        options(object,entries,selection);toggle.hidden=true;draw();loadCityMap();return;
      }
      if(transit==='metro'){
        entries=[['','Barcha yo‘llar'],...Object.entries(routes).map(([key,[name]])=>[key,name])];
        options(object,entries,chosenLine);toggle.hidden=true;draw();return;
      }
      list=buses;entries=list.map(r=>[r.id,'Avtobus '+r.label]);
    }
    if(!list.some(r=>r.id===selection))selection=list[0]?.id||'';
    options(object,entries.length?entries:[['','Ma’lumot kutilmoqda']],selection);
    toggle.hidden=mode!=='cockpit';toggle.textContent=camera==='cabin'?'Tashqi ko‘rinish':'Kabinaga o‘tish';
    draw();if(mode==='cockpit')loadGround(aircraft.get(selection));
  }
  function setMode(value){
    mode=value;panel.dataset.mode=mode;surface.hidden=mode!=='cockpit' && mode!=='transit';status='';busy=false;reportRequest++;nextUpdate=0;
    $('#atlas-title').textContent = {'home-cameras':'Uy kameralari',trends:'Trend radar'}[mode] || 'Dunyo xaritasi';
    document.querySelectorAll('[data-atlas-mode]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.atlasMode===mode)));
    if ($('#media-dialog').open) $('#media-dialog').close();
    if(!surface.hidden){update();poll();}
    window.dispatchEvent(new CustomEvent('atlas-mode',{detail:mode}));
  }
  document.querySelectorAll('[data-atlas-mode]').forEach(b=>b.onclick=()=>setMode(b.dataset.atlasMode));
  window.addEventListener('world-focus',()=>{if(mode!=='atlas')setMode('atlas');});
  window.addEventListener('world-data',e=>{ingest(e.detail.filter(r=>r.kind==='flight'));if(mode==='cockpit')update();});
  window.addEventListener('cockpit-flight',e=>{ingest([e.detail]);region=e.detail.place;selection=e.detail.id;setMode('cockpit');});
  network.onchange=()=>{if(mode==='cockpit')region=network.value;else transit=network.value;
    selection='';status='';reportRequest++;busy=false;nextUpdate=0;update();poll();};
  object.onchange=()=>{if(mode==='transit' && transit==='metro'){chosenLine=object.value;selection='';}
    else {selection=object.value;}update();};
  toggle.onclick=()=>{camera=camera==='cabin'?'chase':'cabin';update();};
  async function poll(){
    if(surface.hidden || state.page!=='live' || document.hidden || busy || Date.now()<nextUpdate)return;
    if(mode==='transit' && transit==='metro')return;
    const area=region==='all'?(aircraft.get(selection)?.place||'Toshkent'):region;
    const id=++reportRequest;busy=true;
    try{
      if(mode==='cockpit'){
        const reports=await rpc('hud-airspace',{region:area});
        if(id!==reportRequest)return;
        ingest(reports);
      }else if(transit==='tashkent'){
        const result=await rpc('hud-tashkent-buses');
        if(id!==reportRequest)return;
        cityState=result.state;
        if(cityState==='active'){
          for(const row of result.items){
            const previous=history.get(row.id)?.at(-1);
            if(previous && ((row.trip && previous.trip && row.trip!==previous.trip) ||
                  (Date.parse(row.at)-Date.parse(previous.at)>120000)))history.delete(row.id);
            record(row);
          }
          const missing=cityBuses.find(row=>row.id===selection && age(row.at)<600);
          cityBuses=[...result.items,...(missing && !result.items.some(row=>row.id===missing.id)?[missing]:[])];
        }else cityBuses=cityBuses.filter(row=>row.id===selection && age(row.at)<600);
        if(selection.startsWith('tashkent:') && !cityBuses.some(row=>row.id===selection)){
          selection='';
        }
      }else{
        const reports=await rpc('hud-buses');
        if(id!==reportRequest)return;buses=reports;buses.forEach(record);
      }
      status='';
    }catch{if(id===reportRequest)status='Yangi kuzatuv olinmadi';}
    finally{if(id===reportRequest){busy=false;nextUpdate=Date.now()+20000;update();}}
  }
  setInterval(poll,1000);
  const tiles=new Map();
  function mercator(lat,lon){
    return [(lon+180)/360*262144,(1-Math.asinh(Math.tan(lat*d2r))/Math.PI)*131072];
  }
  async function loadGround(r){
    if(!r)return;
    const [x,y]=mercator(r.lat,r.lon),key=r.id;
    const prev=tiles.get(key);
    if(prev && Math.hypot(prev.x-x,prev.y-y)<108 && (prev.img || Date.now()-prev.at<35000)){
      return;
    }
    const token=++tileRequest, slot={x,y,at:Date.now(),img:null};
    tiles.set(key,slot);if(tiles.size>12)tiles.delete(tiles.keys().next().value);
    try{
      const result=await rpc('hud-ground-map',{lat:r.lat,lon:r.lon}),img=new Image();
      img.src='data:image/png;base64,'+result.image;await img.decode();slot.img=img;
      if(token===tileRequest && selection===key)draw();
    }catch{if(selection===key)draw();}
  }
  function line(points,color,width=1,close=false){
    if(!points.length)return;ctx.beginPath();
    points.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));if(close)ctx.closePath();
    ctx.strokeStyle=color;ctx.lineWidth=width;ctx.stroke();
  }
  function dot(x,y,r,fill,stroke){
    ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);ctx.fillStyle=fill;ctx.fill();
    if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=1.5;ctx.stroke();}
  }
  function text(value,x,y,color='#dcf6ec',size=12,align='left'){
    ctx.font='600 '+size+'px Geist,system-ui';ctx.textAlign=align;
    ctx.fillStyle=color;ctx.fillText(value,x,y);
  }
  function grid(w,h){
    ctx.fillStyle='#0c222c';ctx.fillRect(0,0,w,h);
    for(let i=0;i<w;i+=28)line([[i,0],[i,h]],'#17303a');
    for(let i=0;i<h;i+=28)line([[0,i],[w,i]],'#17303a');
  }
  function chart(w,h,extent,margin=34){
    const [x1,y1,x2,y2]=extent,k=Math.min((w-margin*2)/(x2-x1),(h-margin*2)/(y2-y1));
    return (x,y)=>[w/2+(x-(x1+x2)/2)*k,h/2+(y-(y1+y2)/2)*k];
  }
  function metro(w,h){
    const stops=metroNetwork.stops.filter(s=>!chosenLine || s[3]===chosenLine);
    const xs=stops.map(s=>s[1]),ys=stops.map(s=>s[2]);
    const project=chart(w,h,[Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)]);
    for(const [x1,y1,x2,y2,code] of metroNetwork.edges){
      if(!chosenLine||chosenLine===code)line([project(x1,y1),project(x2,y2)],routes[code]?.[1]||'#ddd',3.5);
    }
    const occupied=[];
    for(const [name,x,y,code] of stops){
      const [sx,sy]=project(x,y),isSelected=selection===name,colour=routes[code]?.[1]||'#eee';
      picks.push({x:sx,y:sy,id:name});dot(sx,sy,isSelected?6:3,'#0b2429',colour);
    }
    const sorted=[...picks].sort((a,b)=>Number(b.id===selection)-Number(a.id===selection));
    for(const p of sorted){
      const width=ctx.measureText(p.id).width+10, x=clip(p.x+7,4,Math.max(4,w-width)), y=p.y-4;
      if(occupied.some(q=>Math.abs(q.y-y)<15 && x<q.x+q.w && q.x<x+width))continue;
      occupied.push({x,y,w:width});text(p.id,x,y,p.id===selection?'#ffdc80':'#cee1e3',11);
    }
    const station=stops.find(s=>s[0]===selection);
    labels([['Tarmoq','Toshkent metropoliteni'],['Yo‘l',station?routes[station[3]][0]:chosenLine?routes[chosenLine][0]:'4 ta yo‘l'],
      ['Bekatlar',String(stops.length)],['Bekat',station?.[0]||'Xaritadan tanlang']]);
    source.textContent='Toshkent metropoliteni · rasmiy bekatlar sxemasi · 01.12.2026';
  }
  function decode(value){
    let i=0,x=0,y=0;const data=[];
    function delta(){let n=0,shift=0,c;
      do{c=value.charCodeAt(i++)-63;n|=(c&31)<<shift;shift+=5;}while(c>=32 && i<value.length);
      return n&1?~(n>>1):n>>1;}
    while(i<value.length){y+=delta();x+=delta();data.push([x/1e5,-y/1e5]);}return data;
  }
  const shapes=bostonRouteShapes.map(decode);
  function routeTitle(row){
    const direction=[row.origin,row.destination].filter(Boolean).join(' → ');
    return row.ref+(direction?' · '+direction:'');
  }
  const providerUrls=['https://yandex.uz/maps/10335/tashkent/transport/buses/',
    'https://atto.uz/uz','https://t.me/tash3tm_bot'];
  providerLinks.forEach((link,index)=>link.onclick=()=>{
    rpc('hud-open-source',{url:providerUrls[index]}).catch(error=>toast(error.message,true));
  });
  async function loadCityMap(){
    if(cityMap || Date.now()-cityRequest<120000)return;
    cityRequest=Date.now();
    try{
      const result=await rpc('hud-tashkent-map'), img=new Image();
      img.src='data:image/png;base64,'+result.image;await img.decode();cityMap=img;draw();
    }catch{}
  }
  function cityRoutes(w,h){
    const vehicle=cityBuses.find(row=>row.id===selection);
    const normal=name=>(name||'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,'');
    const selected=vehicle?tashkentBusRoutes.find(row=>vehicle.ref && row.ref===vehicle.ref &&
      normal(vehicle.destination) && normal(vehicle.destination)===normal(row.destination)):
      tashkentBusRoutes.find(row=>row.id===selection);
    const trail=vehicle?(history.get(vehicle.id)||[]):[];
    const ref=vehicle?.route||selected?.ref;
    const shown=selected?[selected]:vehicle?[]:tashkentBusRoutes;
    const merc=([lon,lat])=>mercator(lat,lon).map(v=>v*2);
    const [cx,cy]=merc([69.28,41.31]);
    const tracks=trail.map(row=>merc([row.lon,row.lat]));
    const activePosition=vehicle && merc([vehicle.lon,vehicle.lat]);
    const nearby=vehicle && !selected?[[activePosition[0]-52,activePosition[1]-52],[activePosition[0]+52,activePosition[1]+52]]:[];
    const bounds=[...(selected?selected.paths.flat().map(merc):nearby),...tracks,...(activePosition?[activePosition]:[])];
    if(!bounds.length)bounds.push([cx-225,cy-196],[cx+225,cy+196]);
    const xs=bounds.map(p=>p[0]),ys=bounds.map(p=>p[1]);
    const put=chart(w,h,[Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)],24);
    if(cityMap){
      const [x,y]=put(cx-256,cy-256),[right,bottom]=put(cx+256,cy+256);
      ctx.save();ctx.globalAlpha=.36;ctx.drawImage(cityMap,x,y,right-x,bottom-y);
      ctx.globalAlpha=.44;ctx.fillStyle='#0c222c';ctx.fillRect(x,y,right-x,bottom-y);ctx.restore();
    }
    routeChoices=[];
    for(const row of shown){
      const shade=selected?'#4be4ca':['#547b89','#8199bf','#749e96'][parseInt(row.ref)%3];
      for(const path of row.paths){
        const points=path.map(point=>put(...merc(point)));
        line(points,shade,selected?3:1.1);
        if(!selected)routeChoices.push({id:row.id,points});
      }
    }
    if(selected){
      const terminalStops=selected.stops.length>1
        ? [['A',selected.stops[0].slice(1)],['B',selected.stops.at(-1).slice(1)]]
        : [];
      for(const [tag,point] of terminalStops){
        const [x,y]=put(...merc(point));
        dot(x,y,8,'#123c40','#83fbe5');text(tag,x,y+4,'#f0fffa',10,'center');
      }
      for(const [name,lon,lat] of selected.stops){
        const [x,y]=put(...merc([lon,lat]));
        dot(x,y,2.5,'#dbfff7');
        picks.push({x,y,id:selected.id,name});
      }
    }
    line(tracks.map(p=>put(...p)),'#ffc666',3.5);
    const vehicles=vehicle?[vehicle]:cityBuses;
    for(const row of vehicles){
      const [x,y]=put(...merc([row.lon,row.lat]));
      if(x<0||x>w||y<0||y>h)continue;
      picks.push({id:row.id,x,y});
      const fresh=age(row.at)<=180, active=row.id===selection;
      const tone=fresh?(active?'#ffd48e':'#8ce9cb'):'#a6b9c2';
      dot(x,y,active?8:4,'#123c40',tone);
      if(Number.isFinite(row.bearing)){
        const angle=row.bearing*d2r;
        line([[x,y],[x+Math.sin(angle)*12,y-Math.cos(angle)*12]],tone,2);
      }
      if(active)text(row.label,x+12,y-7,tone);
    }
    if(vehicle){
      labels([['Yo‘nalish',ref||'—'],['Qayerga',vehicle.destination||'—'],
        ['GPS vaqti',rowTime(vehicle.at,180)],['GPS izi',trail.length+' nuqta']]);
    }else{
      const stateLabel={loading:'Tekshirilmoqda',not_configured:'Oqim sozlanmagan',error:'Oqimga ulanilmadi',
        active:cityBuses.length?cityBuses.length+' ta avtobus':'Yangi GPS nuqtasi yo‘q'};
      labels([['Yo‘nalish',ref||'Xaritadan tanlang'],['Qayerdan',selected?.origin||'—'],
        ['Qayerga',selected?.destination||'—'],['GPS holati',stateLabel[cityState]||'—']]);
    }
    source.textContent=(cityState==='active'?'GTFS Realtime · GPS nuqtalari · ':'')+
      '© OpenStreetMap ishtirokchilari · ODbL 1.0 · avtobus yo‘nalishlari';
  }
  function busMap(w,h){
    const all=shapes.flat(),xs=all.map(p=>p[0]*.74),ys=all.map(p=>p[1]);
    const proj=chart(w,h,[Math.min(...xs),Math.min(...ys),Math.max(...xs),Math.max(...ys)]);
    const put=(lon,lat)=>proj(lon*.74,-lat);
    for(const sh of shapes)line(sh.map(([lon,negLat])=>put(lon,-negLat)),'#657688',4);
    const row=buses.find(r=>r.id===selection);
    if(row)line((history.get(row.id)||[]).map(r=>put(r.lon,r.lat)),'#ffbd60',4);
    for(const b of buses){
      const [x,y]=put(b.lon,b.lat);picks.push({x,y,id:b.id});
      dot(x,y,selection===b.id?7:4,age(b.at)>180?'#6e7a82':selection===b.id?'#ffbd60':'#79dbbf','#153326');
      if(selection===b.id)text(b.label,x+11,y-5);
    }
    labels([['Yo‘nalish','Boston · 1'],['Transport',row?row.label:'—'],['Kuzatuv',row?rowTime(row.at,180):'—'],
      ['Iz',row?(history.get(row.id)?.length||0)+' nuqta':'—']]);
    source.textContent=[status,'MBTA · GPS kuzatuvlari · 20 soniyada yangilanadi'].filter(Boolean).join(' · ');
  }
  const square=document.createElement('canvas');square.width=square.height=512;
  const tilePen=square.getContext('2d');
  function cockpit(w,h){
    const r=aircraft.get(selection), horizon=h*.37;
    const sky=ctx.createLinearGradient(0,0,0,horizon);sky.addColorStop(0,'#102739');sky.addColorStop(1,'#679597');
    ctx.fillStyle=sky;ctx.fillRect(0,0,w,horizon);ctx.fillStyle='#18363b';ctx.fillRect(0,horizon,w,h-horizon);
    const heading=Number.isFinite(r?.heading)?r.heading:0, g=r && tiles.get(r.id);
    if(r && g?.img){
      const [x,y]=mercator(r.lat,r.lon);tilePen.setTransform(1,0,0,1,0,0);
      tilePen.fillStyle='#213d41';tilePen.fillRect(0,0,512,512);
      tilePen.translate(256,256);tilePen.rotate(-heading*d2r);
      tilePen.drawImage(g.img,g.x-x-256,g.y-y-256);
      const trail=history.get(r.id)||[];
      if(trail.length>1){
        tilePen.beginPath();
        trail.forEach((point,i)=>{const [px,py]=mercator(point.lat,point.lon);
          if(i)tilePen.lineTo(px-x,py-y);else tilePen.moveTo(px-x,py-y);});
        tilePen.strokeStyle='#da7028';tilePen.lineWidth=3;tilePen.stroke();
      }
      ctx.save();ctx.globalAlpha=.76;
      for(let py=Math.floor(horizon);py<h;py+=2){
        const t=(py-horizon)/(h-horizon),inv=1/(.20+Math.max(t,0));
        const sy=clip(284-inv*55,1,509),sw=clip(inv*151,22,512);
        ctx.drawImage(square,256-sw/2,sy,sw,2,0,py,w,2);
      }ctx.restore();
    }else{
      for(let col=-6;col<=6;col++)line([[w/2+col*8,horizon],[w/2+col*w*.19,h]],'#33575b');
      for(let j=1;j<7;j++){const y=horizon+(h-horizon)*(j/7)**2;line([[0,y],[w,y]],'#34595c');}
    }
    line([[0,horizon],[w,horizon]],'#abf4cb');const mid=w/2;
    for(let tick=Math.ceil((heading-45)/5)*5;tick<heading+45;tick+=5){
      const x=mid+(tick-heading)*w/90;
      line([[x,12],[x,tick%15===0?24:19]],'#9ee8be');
      if(tick%15===0)text(String((tick+360)%360),x,37,'#c4f9dc',10,'center');
    }
    if(camera==='cabin'){
      line([[mid-49,h*.52],[mid-12,h*.52],[mid-7,h*.55],[mid,h*.52],[mid+7,h*.55],[mid+12,h*.52],[mid+49,h*.52]],'#c8ffba',2);
      line([[0,h*.40],[w*.11,h*.88],[w*.23,h],[0,h]],'#41616c',8);
      line([[w,h*.40],[w*.89,h*.88],[w*.77,h],[w,h]],'#41616c',8);
    }else{
      ctx.save();ctx.translate(mid,h*.61);const k=Math.min(w/265,h/180,2);
      ctx.scale(k,k);ctx.beginPath();ctx.moveTo(0,-25);for(const [x,y] of [[4,-8],[51,10],[50,14],[5,6],[3,23],[14,30],[13,32],[0,29],[-13,32],[-14,30],[-3,23],[-5,6],[-50,14],[-51,10],[-4,-8]])ctx.lineTo(x,y);
      ctx.closePath();const metal=ctx.createLinearGradient(-20,0,20,0);
      metal.addColorStop(0,'#596e7a');metal.addColorStop(.46,'#d5e3df');metal.addColorStop(.58,'#91a5ae');metal.addColorStop(1,'#465b68');
      ctx.fillStyle=metal;ctx.fill();ctx.strokeStyle='#243c45';ctx.stroke();
      line([[-48,11],[-5,1],[0,-23],[5,1],[48,11]],'#8299a1',1);
      line([[0,28],[0,8],[2,3]],'#536e79',2);
      for(const x of [-16,16]){ctx.fillStyle='#536a73';ctx.fillRect(x-2,1,4,9);}
      ctx.restore();
    }
    if(r && camera==='cabin'){
      for(const [x,label,value] of [[16,'KM/SOAT',r.speed_kmh],[w-64,'METR',r.altitude_m]]){
        if(!Number.isFinite(value))continue;
        const y=h*.46;
        ctx.fillStyle='#102a2cd9';ctx.fillRect(x-4,y-22,53,43);
        for(let tick=-2;tick<=2;tick++)line([[x+42,y+tick*8],[x+46,y+tick*8]],'#9ee8be');
        text(label,x,y-8,'#8bc6b1',9);text(String(Math.round(value)),x,y+10,'#deffe2',15);
      }
    }
    text(r?.title||'Parvoz kuzatuvi kutilmoqda',16,h-20,'#eefff6',15);
    labels([['Balandlik',r?Math.round(r.altitude_m).toLocaleString('uz-UZ')+' m':'—'],
      ['Yerga nisbatan tezlik',Number.isFinite(r?.speed_kmh)?r.speed_kmh+' km/soat':'—'],
      ['Kurs',Number.isFinite(r?.heading)?Math.round(r.heading)+'°':'—'],['Kuzatuv',r?rowTime(r.at,150):'—']]);
    source.textContent=[status,'ADSB.lol · '+(r?.place||regionNames[0]),g?.img?'© OpenStreetMap ishtirokchilari':'Yer xaritasi mavjud emas'].filter(Boolean).join(' · ');
  }
  function draw(){
    if(mode==='atlas' || surface.hidden)return;
    const w=canvas.clientWidth,h=canvas.clientHeight;if(w<4||h<4)return;
    const dpr=Math.min(devicePixelRatio||1,2);
    if(canvas.width!==Math.round(w*dpr)||canvas.height!==Math.round(h*dpr)){
      canvas.width=Math.round(w*dpr);canvas.height=Math.round(h*dpr);
    }
    ctx.setTransform(dpr,0,0,dpr,0,0);ctx.textAlign='left';grid(w,h);picks=[];
    if(mode==='cockpit')cockpit(w,h);
    else if(transit==='metro')metro(w,h);
    else if(transit==='tashkent')cityRoutes(w,h);
    else busMap(w,h);
  }
  canvas.onclick=e=>{
    const rect=canvas.getBoundingClientRect(),x=e.clientX-rect.left,y=e.clientY-rect.top;
    if(mode==='transit' && transit==='tashkent'){
      const bus=picks.find(p=>p.id.startsWith('tashkent:') && Math.hypot(p.x-x,p.y-y)<12);
      if(bus){selection=bus.id;update();return;}
    }
    if(mode==='transit' && transit==='tashkent' && !selection){
      let best=9, chosen='';
      for(const {id,points} of routeChoices)for(let i=1;i<points.length;i++){
        const [ax,ay]=points[i-1], [bx,by]=points[i];
        const dx=bx-ax,dy=by-ay;
        const t=clip(((x-ax)*dx+(y-ay)*dy)/(dx*dx+dy*dy||1),0,1);
        const distance=Math.hypot(x-ax-t*dx,y-ay-t*dy);
        if(distance<best){best=distance;chosen=id;}
      }
      if(chosen){selection=chosen;update();}
      return;
    }
    const nearest=picks.map(p=>[Math.hypot(x-p.x,y-p.y),p]).sort((a,b)=>a[0]-b[0])[0];
    if(nearest && nearest[0]<18){
      if(nearest[1].name){source.textContent='Bekat · '+nearest[1].name+' · © OpenStreetMap ishtirokchilari';return;}
      selection=nearest[1].id;update();
    }
  };
  new ResizeObserver(draw).observe(canvas);
})();
