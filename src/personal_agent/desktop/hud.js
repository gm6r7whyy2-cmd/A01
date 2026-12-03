(() => {
  const earth = $('#hud-earth');
  const canvas = $('#hud-map');
  const ctx = canvas.getContext('2d');
  const atlasBuffer=document.createElement('canvas');
  const atlasPen=atlasBuffer.getContext('2d');
  const image = new Image();
  const landLayer = document.createElement('canvas');
  const raster = landLayer.getContext('2d');
  const nightTexture = document.createElement('canvas');
  nightTexture.width = nightTexture.height = 0;
  const night = new Image();
  night.onload = () => {
    nightTexture.width = night.naturalWidth;
    nightTexture.height = night.naturalHeight;
    const pen = nightTexture.getContext('2d');
    pen.fillStyle = '#3b5877';
    pen.fillRect(0, 0, nightTexture.width, nightTexture.height);
    // Preserve terrain relief and city lights under the HUD's blue palette.
    pen.globalCompositeOperation = 'luminosity';
    pen.drawImage(night, 0, 0);
    pen.globalCompositeOperation = 'source-over';
    pen.fillStyle = '#13294328';
    pen.fillRect(0, 0, nightTexture.width, nightTexture.height);
    dirty = true;
  };
  night.onerror = () => { $('#atlas-credit').textContent = 'Natural Earth'; dirty = true; };
  night.src = 'earth-night.jpg';
  const hiddenLayers=new Set();
  const layerControls=[...document.querySelectorAll('[data-layer]')];
  for(const input of layerControls)input.onchange=()=>{
    if(input.checked)hiddenLayers.delete(input.dataset.layer);
    else hiddenLayers.add(input.dataset.layer);
    render();
  };
  const worldView = {lat:0,lon:27,zoom:1};
  const uzbekistanView = {lat:41.6,lon:64.2,zoom:12};
  let view = {...worldView}, dirty = true;
  let data = {items: [], relations: [], topics: [], feeds: {}};
  let filter = 'all', inspected, selection, location, locationLoaded = false, loadedEnv, initialized = false;
  let newsDay = tashkentDay.format(Date.now());
  let requestRunning = false, requestNumber = 0, nextPoll = 0, nextRefresh = 0;
  let mapItems = [], positions = new Map(), markerKey = '', rowsKey = '', drawings = [];
  let observations=[];
  window.addEventListener('world-data', event=>{
    observations=event.detail;
    render();
  });
  window.addEventListener('world-focus', event=>{
    filter='all';
    document.querySelectorAll('[data-hud-filter]').forEach(tab=>tab.setAttribute('aria-pressed',String(tab.dataset.hudFilter===filter)));
    const layer=layerControls.find(input=>input.dataset.layer===event.detail.kind);
    if(layer){layer.checked=true;hiddenLayers.delete(event.detail.kind);}
    select(event.detail,true);
  });
  let layout, leaders = [];

  const dialog = $('#hud-settings-dialog');
  const status = $('#hud-feed-state');
  const locationForm = $('#hud-location-form');
  const settingsStatus = $('#hud-settings-message');
  const street = $('#hud-street-view');
  let streetRequest=0;

  const make = (tag, text, cls) => {
    const node = document.createElement(tag);
    if(text) node.textContent = text;
    if(cls) node.className = cls;
    return node;
  };
  const fmt = number => Number(number).toFixed(3);
  const color = signal => signal?.home ? '#91f7ed' : (signal?.priority || signal?.matches?.length) ? '#ffc96d'
    : signal?.topic === 'Iqtisod' ? '#b7a9ff' : '#65dcff';

  image.onload = () => {
    landLayer.width=image.naturalWidth;
    landLayer.height=image.naturalHeight;
    raster.drawImage(image,0,0);
    const map=raster.getImageData(0,0,landLayer.width,landLayer.height);
    for(let i=0;i<map.data.length;i+=4){
      const land=map.data[i]/255;
      map.data[i]=9+land*25;map.data[i+1]=19+land*37;map.data[i+2]=41+land*60;
      map.data[i+3]=255;
    }
    raster.putImageData(map,0,0);
    dirty = true;
  };
  image.src = hudLandUrl;

  function moveTo(lat, lon, zoom) {
    view = {lat, lon: ((lon + 540) % 360) - 180, zoom};
    dirty = true;
    refreshAtlas();
  }

  // Kavrayskiy VII narrows the meridians toward the poles.
  const parallelWidth=lat=>Math.sqrt(1-.75*Math.min(1,Math.abs(lat)/90)**2);
  function project(point) {
    const delta=((point.lon-view.lon+540)%360)-180;
    return {x:layout.width*(.5+delta*view.zoom*parallelWidth(point.lat)/360),
            y:layout.height*(.5+(view.lat-point.lat)*view.zoom/180)};
  }

  function setupPixels(width,height) {
    const ratio=Math.min(devicePixelRatio||1,2);
    canvas.width=Math.round(width*ratio);canvas.height=Math.round(height*ratio);
    ctx.setTransform(ratio,0,0,ratio,0,0);
    atlasBuffer.width=canvas.width;atlasBuffer.height=canvas.height;
    atlasPen.setTransform(ratio,0,0,ratio,0,0);
    layout={width,height};
  }

  function drawAtlas(){
    const {width,height}=layout;
    atlasPen.fillStyle='#0c162c';atlasPen.fillRect(0,0,width,height);
    const w=width*view.zoom,h=height*view.zoom;
    const top=height/2+(view.lat-90)*h/180;
    const texture=nightTexture.width ? nightTexture : landLayer;
    if(texture.width){
      const offset=((view.lon%360)+360)%360/360*texture.width;
      for(let y=Math.max(0,Math.ceil(top));y<Math.min(height,top+h);y+=2){
        const v=(y-top)/h, span=w*parallelWidth(90-180*v),left=(width-span)/2;
        const sh=Math.min(texture.height*(2/h),texture.height*(1-v));
        atlasPen.drawImage(texture,offset,v*texture.height,texture.width-offset,sh,
          left,y,span*(1-offset/texture.width),2.1);
        if(offset)atlasPen.drawImage(texture,0,v*texture.height,offset,sh,
          left+span*(1-offset/texture.width),y,span*offset/texture.width,2.1);
      }
    }
    const step=view.zoom>3?10:30;
    atlasPen.beginPath();
    for(let lon=-180;lon<180;lon+=step){
      for(let lat=-90;lat<=90;lat+=3){
        const p=project({lat,lon});if(lat===-90)atlasPen.moveTo(p.x,p.y);else atlasPen.lineTo(p.x,p.y);
      }
    }
    for(let lat=-90;lat<=90;lat+=step){
      const y=project({lat,lon:0}).y, size=w*parallelWidth(lat);
      atlasPen.moveTo((width-size)/2,y);atlasPen.lineTo((width+size)/2,y);
    }
    atlasPen.lineWidth=.65;atlasPen.strokeStyle='#8eb8f43a';atlasPen.stroke();
    atlasPen.font='10px Consolas, monospace';atlasPen.fillStyle='#abc4e7';
    for(let lat=-60;lat<=60;lat+=30){
      const y=project({lat,lon:0}).y;
      if(y>35 && y<height-30)atlasPen.fillText(Math.abs(lat)+'°'+(lat>0?'N':lat<0?'S':''),6,y-4);
    }
    atlasPen.save();atlasPen.textAlign='center';atlasPen.font='10px Geist, sans-serif';
    atlasPen.beginPath();
    for(const line of atlasBorders){
      let last;
      for(const [lon,lat] of line){
        const p=project({lat,lon});
        if(!last || Math.abs(p.x-last.x)>layout.width*.5)atlasPen.moveTo(p.x,p.y);else atlasPen.lineTo(p.x,p.y);
        last=p;
      }
    }
    atlasPen.lineWidth=view.zoom>3?.9:.72;atlasPen.strokeStyle='#c5d9f47d';atlasPen.stroke();
    if(view.zoom>=4 && Math.abs(((uzbekistanView.lon-view.lon+540)%360)-180)<90){
      atlasPen.save();atlasPen.beginPath();
      for(const ring of uzbekistanBoundary){
        for(let i=0;i<ring.length;i++){
          const [lon,lat]=ring[i],point=project({lon,lat});
          if(i===0)atlasPen.moveTo(point.x,point.y);else atlasPen.lineTo(point.x,point.y);
        }
        atlasPen.closePath();
      }
      atlasPen.fillStyle='#659aff32';atlasPen.fill('evenodd');
      atlasPen.lineWidth=1.45;atlasPen.strokeStyle='#87d4ff';atlasPen.stroke();
      atlasPen.restore();
    }
    const cities=[['TOSHKENT',41.31,69.28],['OSTONA',51.16,71.43],['BISHKEK',42.87,74.60],['DUSHANBE',38.56,68.79],
      ['SAMARQAND',39.65,66.96],['NUKUS',42.46,59.61],['BUXORO',39.77,64.42],
      ['URGANCH',41.55,60.63],['NAVOIY',40.10,65.38],['QARSHI',38.86,65.79],['TERMIZ',37.22,67.28],
      ['JIZZAX',40.12,67.84],['NAMANGAN',41.00,71.67],['ANDIJON',40.78,72.35],['FARG‘ONA',40.38,71.79],['ASHXOBOD',37.96,58.33],['PEKIN',39.9,116.4],['ANQARA',39.93,32.86],['DEHLI',28.61,77.21]];
    if (view.zoom < 2.5) {
      atlasPen.font = '600 11px Geist, sans-serif';
      atlasPen.lineWidth = 3;
      atlasPen.strokeStyle = '#0c172f';
      atlasPen.fillStyle = '#dceaff';
      const regions = [['Shimoliy Amerika', 44, -103], ['Janubiy Amerika', -15, -57], ['Yevropa', 53, 16],
        ['Afrika', 9, 19], ['Osiyo', 53, 98], ['Avstraliya', -25, 134]];
      for (const [label, lat, lon] of regions) {
        const {x,y} = project({lat, lon});
        const padding = atlasPen.measureText(label).width / 2 + 8;
        if (x < 0 || x > width || y < 0 || y > height) continue;
        const labelX = Math.min(width - padding, Math.max(padding, x));
        atlasPen.strokeText(label, labelX, y);
        atlasPen.fillText(label, labelX, y);
      }
    }
    atlasPen.textAlign='left';atlasPen.font='600 11px Geist, sans-serif';
    const boxes=[];
    for(const [name,lat,lon] of view.zoom < 2.5 ? cities.slice(0, 1) : cities){
      const p=project({lat,lon}),w=atlasPen.measureText(name).width;
      if(p.x<0 || p.y<0 || p.x>width || p.y>height)continue;
      if(boxes.some(b=>Math.abs(p.y-b.y)<15 && p.x<b.x+b.w+8 && p.x+w+8>b.x))continue;
      boxes.push({x:p.x,y:p.y,w});
      atlasPen.fillStyle='#0c172fde';atlasPen.fillRect(p.x+5,p.y+4,w+6,14);
      atlasPen.fillStyle=name==='TOSHKENT'?'#a9e7ff':'#dceaff';atlasPen.fillText(name,p.x+8,p.y+15);
    }
    atlasPen.textAlign='center';atlasPen.fillStyle='#abc4e7';
    const oceans=[['TINCH OKEANI',1,-131],['ATLANTIKA OKEANI',-22,-31],['HIND OKEANI',-29,78]];
    for(const [label,lat,lon] of oceans){
      const p=project({lat,lon});atlasPen.fillText(label,p.x,p.y);
    }
    atlasPen.restore();
    for(const {point,x,y} of leaders){
      atlasPen.beginPath();atlasPen.moveTo(point.x,point.y);atlasPen.lineTo(x,y);
      atlasPen.strokeStyle='#91c9dba6';atlasPen.stroke();
    }
  }

  function positionMonitors(items){
    leaders=[];
    const {width,height}=layout;
    const taken=[...positions.values()].map(p=>({x:p.x-12,y:p.y-12,w:24,h:24}));
    const intersects=(a,b)=>a.x<b.x+b.w+4 && a.x+a.w+4>b.x && a.y<b.y+b.h+3 && a.y+a.h+3>b.y;
    const ranked=items.map((item,index)=>({item,node:$('#hud-markers').children[index]}))
      .filter(({item})=>item.embedded || item.kind==='camera' || item.political)
      .sort((a,b)=>Number(b.item.id===inspected)-Number(a.item.id===inspected) ||
                    monitorPriority(a.item)-monitorPriority(b.item) || Number(!!b.item.captured)-Number(!!a.item.captured));
    const visibleFeeds=new Set();
    const counts={};
    const compact=width<550;
    const limits={live:compact?1:width<920?3:5,techLive:1,tech:compact?1:width<920?3:5,camera:compact?1:2,news:1};
    for(const {item,node} of ranked){
      const card=node.querySelector('.map-card');
      if(!card)continue;
      const point=positions.get(item.id);
      card.hidden=true;
      const headline=item.kind==='news';
      const type=item.kind==='broadcast'?(item.recent?'tech':item.topic==='Texnologiya'?'techLive':'live'):item.kind;
      const feed=headline || item.recent?item.source:item.id;
      const w=headline?(width<720?117:153):(compact?88:112);
      const h=headline?52:(compact?54:72);
      if(!point || counts[type]>=limits[type] || visibleFeeds.has(feed))continue;
      let chosen;
      for(const d of [8,35,75,125,190]){
        for(const [dx,dy] of [[1,-1],[-1,-1],[1,1],[-1,1],[0,-1],[0,1]]){
          const x=Math.max(4,Math.min(width-w-4,point.x+(dx<0?-w-d:dx>0?d:-w/2)));
          const y=Math.max(38,Math.min(height-h-8,point.y+(dy<0?-h-d:d)));
          const area={x,y,w,h};
          if(!taken.some(box=>intersects(area,box))){chosen=area;break;}
        }
        if(chosen)break;
      }
      if(!chosen)continue;
      visibleFeeds.add(feed);counts[type]=(counts[type]||0)+1;taken.push(chosen);
      card.style.cssText='left:'+(chosen.x-point.x+13)+'px;top:'+(chosen.y-point.y+13)+'px;width:'+w+'px;height:'+h+'px';
      card.hidden=false;
      leaders.push({point,x:chosen.x+w/2,y:chosen.y+h/2});
    }
  }

  function monitorPriority(item){
    if(item.kind==='broadcast')return item.topic==='Texnologiya'?0:item.poster?1:2;
    return item.kind==='camera'?3:4;
  }

  const normalizePlace=(point)=>Number.isFinite(point.lat) && Number.isFinite(point.lon);
  let storyPicked=false,stories=[],activeStory,storyKey='',headlineKey='';
  const captions=new Map();
  const selector=$('#story-select'), evidence=$('#story-evidence'), details=$('#story-details');
  function openStorySource(row,video){
    if(row.channel && video)window.dispatchEvent(new CustomEvent('world-monitor',{detail:row.channel}));
    else safeOpen(video?row.video_url:row.url);
  }
  function showEvidence(){
    const story=stories.find(s=>s.id===activeStory);
    evidence.replaceChildren();
    if(!story)return;
    evidence.append(make('p',story.type+' · '+story.reason));
    for(const row of [story.a,story.b]){
      const line=make('div','','evidence-row'),title=make('strong',row.title);
      const at=new Date(row.at);
      line.append(make('small',row.source+' · '+(row.kind==='caption'?'Efir subtitri · ':'')+(row.kind==='caption'?at.toLocaleString('uz-UZ'):at.toLocaleDateString('uz-UZ'))),title);
      if(row.kind==='caption')line.append(make('p',row.detail));
      for(const [label,isVideo] of [['Manba ↗',false],[row.channel?'Efirni ochish':'Video ↗',true]]){
        if(isVideo?!row.video_url&&!row.channel:!row.url)continue;
        const action=make('button',label,'atlas-action');action.type='button';action.onclick=()=>openStorySource(row,isVideo);
        line.append(action);
      }
      evidence.append(line);
    }
  }
  function updateStories(){
    const fresh=[...captions.values()].filter(c=>Date.now()-Date.parse(c.at)<1800000);
    const next=hudStories.collect([...data.items,...fresh]),key=JSON.stringify(next);
    if(key===storyKey)return;
    storyKey=key;stories=next;
    if(!storyPicked || activeStory===undefined || (activeStory && !stories.some(s=>s.id===activeStory)))activeStory=stories[0]?.id||'';
    selector.replaceChildren(...stories.map(s=>new Option((s.archive?'Arxiv · ':'')+s.topic+' · '+s.type,s.id)),new Option('Chiziqlarni yashirish',''));
    selector.value=activeStory;showEvidence();
  }
  selector.onchange=()=>{storyPicked=true;activeStory=selector.value;details.disabled=!activeStory;showEvidence();dirty=true;};
  details.onclick=()=>{evidence.hidden=!evidence.hidden;details.setAttribute('aria-expanded',String(!evidence.hidden));dirty=true;};
  window.addEventListener('broadcast-caption',event=>{
    const {channel,text,language}=event.detail;
    const now=Date.now(),bucket=Math.floor(now/30000),key=channel.id+':'+bucket;
    const old=captions.get(key);
    if(old?.last===text)return;
    for(const [id,cue] of captions)if(now-Date.parse(cue.at)>1800000)captions.delete(id);
    const raw=((old?.raw||'')+' '+text).trim().slice(-1100);
    captions.set(key,{...channel,channel,id:'caption:'+key,kind:'caption',source:channel.title,
      title:channel.title+' · efir subtitri',detail:raw,raw,last:text,language,at:new Date(now).toISOString()});
    if(!old)render();
  });
  let translating=false;
  setInterval(async()=>{
    if(translating || document.hidden || state.page!=='live')return;
    const now=Date.now();
    const cues=[...captions.values()].filter(c=>!c.done && now-Date.parse(c.at)>6000 && now-Date.parse(c.at)<1800000).slice(-5);
    if(!cues.length)return;
    translating=true;
    try{
      for(const cue of cues){
        const result=await rpc('hud-caption-uz',{text:cue.raw,language:cue.language});
        if(result && !result.status){cue.detail=result.text;cue.original={detail:cue.raw};cue.done=true;}
      }
      render();
    }catch{}finally{translating=false;}
  },5000);
  function signalKind(item){
    if(item.kind==='telegram')return 'telegram';
    if(item.priority || item.matches?.length)return 'watch';
    if(item.kind==='news' && item.language==='uz')return 'regional-news';
    return item.kind;
  }
  const hazards=new Set(['earthquake','natural','disaster']);
  const signalLabels={telegram:'Telegram xabari',watch:'Kuzatuv signali',news:'Jahon yangiligi','regional-news':'Mahalliy nashr',
    camera:'Kamera',flight:'Parvoz',weather:'Ob-havo'};
  function updateHeadlines(){
    const list=data.items.filter(row=>row.kind==='news' && publishedToday(row.at)).sort((a,b)=>Number(b.language==='uz')-Number(a.language==='uz') || new Date(b.at)-new Date(a.at)).slice(0,3);
    $('#news-empty').hidden=Boolean(list.length);
    if(!list.length)$('#news-empty').textContent='Bugun uchun yangi xabar hozircha kelmadi.';
    const key=JSON.stringify(list.map(r=>[r.id,r.title,signalKind(r)]));
    if(key===headlineKey)return;headlineKey=key;
    const shelf=$('#regional-headlines');shelf.hidden=!list.length;shelf.replaceChildren();
    for(const item of list){
      const button=make('button');button.type='button';
      button.dataset.signalKind=signalKind(item);
      button.append(make('small',signalLabels[signalKind(item)]+' · '+item.source+' · '+formatDate(item.at,item.date_only?{day:'numeric',month:'short'}:{hour:'2-digit',minute:'2-digit'})),make('strong',item.title));
      button.onclick=()=>{window.dispatchEvent(new CustomEvent('world-focus',{detail:item}));$('#hud-detail').scrollIntoView({block:'nearest'});};
      shelf.append(button);
    }
  }
  function visibleItems() {
    if(filter === 'graph' || filter === 'telegram') return [];
    const rows = filtered().filter(item => Number.isFinite(item.lat) && Number.isFinite(item.lon));
    return [...new Map(rows.map(item => [item.id, item])).values()].slice(0,55);
  }

  function updateMarkers() {
    const items = [...mapItems];
    if(location) items.push({...location, id:'home', home:true, title:location.label});
    const key = JSON.stringify(items.map(({id,title,image_url,at,poster,embedded})=>[id,title,image_url,at,poster,embedded]));
    if(key !== markerKey) {
      markerKey = key;
      $('#hud-markers').replaceChildren();
      for(const item of items) {
        const button = make('button', '', 'hud-pin');
        button.type = 'button';
        button.dataset.kind=item.kind || 'home';
        if(item.kind==='camera' || item.kind==='broadcast' || item.kind==='flight'){
          button.textContent={camera:'◉',broadcast:'▶',flight:'✈'}[item.kind];
        }
        if(item.topic==='Texnologiya')button.dataset.videoStyle='tech';
        if(hazards.has(item.kind)){
          button.textContent={earthquake:'M',natural:'◆',disaster:'!'}[item.kind];
        }
        if(item.kind==='weather')button.textContent=item.symbol;
        button.title = item.title;
        button.setAttribute('aria-label', item.title);
        button.style.setProperty('--pin-color', color(item));
        if(item.kind==='news' && item.political){
          const card=make('span','','map-card politics-card');
          card.append(make('small',item.source),make('strong',item.title));button.append(card);
        }
        if(item.kind==='camera' || item.embedded){
          const card=make('span','','map-card');
          const thumb=make(item.kind==='camera'||item.poster?'img':'canvas','','map-preview');
          const label=make('span',item.title,'map-card-title');
          const status=item.recent?formatDate(item.at,{day:'numeric',month:'short'}):
            item.poster?'Efir':item.preview?'Kurort surati':item.kind==='camera'?'Kadr':'Efir';
          const type=make('span',status,'map-type');
          if(thumb.tagName==='IMG'){
            thumb.alt='';thumb.onerror=()=>{thumb.hidden=true;};
            thumb.src=item.poster||item.image_url;
            if(item.poster)thumb.loading='lazy';
          }else{
            thumb.dataset.channelPreview=item.id;thumb.width=160;thumb.height=90;thumb.hidden=true;
          }
          if(item.kind==='camera' && item.at){
            label.title=new Date(item.at).toLocaleString('uz-UZ');
            const at=new Date(item.at), old=Date.now()-at.getTime()>86400000;
            type.textContent='KADR · '+(old?at.toLocaleDateString('uz-UZ',{day:'numeric',month:'short'}):
              at.toLocaleTimeString('uz-UZ',{hour:'2-digit',minute:'2-digit'}));
          }
          card.append(thumb,type,label);
          if(item.kind==='broadcast')card.append(make('span','▶','map-play'));
          button.append(card);
        }
        button.onclick = () => {
          const latest=mapItems.find(row=>row.id===item.id)||item;
          if(item.kind==='flight')select(latest);
          else if(item.home)showHome();
          else {select(latest);window.dispatchEvent(new CustomEvent('world-monitor',{detail:latest}));}
        };
        $('#hud-markers').append(button);
      }
    }
    positions = new Map();
    const displaced=[];
    items.forEach((item, index) => {
      const node = $('#hud-markers').children[index];
      const point = project(item);
      node.hidden = (item.kind==='weather' && view.zoom<2 && item.id!=='weather:Toshkent') || !point || point.x < 0 || point.y < 0 ||
        point.x > layout.width || point.y > layout.height;
      node.classList.toggle('selected', selection === item.id);
      if(!node.hidden) {
        const anchor={...point};
        // Keep nearby newsroom and resort pins independently clickable.
        const near=q=>[...positions.values()].some(p=>Math.hypot(p.x-q.x,p.y-q.y)<24);
        if(near(point)){
          let found=false;
          for(const radius of [25,48,68]){
            for(let angle=0;angle<Math.PI*2;angle+=Math.PI/4){
              const q={x:anchor.x+radius*Math.cos(angle),y:anchor.y+radius*Math.sin(angle)};
              if(q.x<12 || q.y<28 || q.x>layout.width-12 || q.y>layout.height-12 || near(q))continue;
              Object.assign(point,q);found=true;break;
            }
            if(found)break;
          }
          if(found)displaced.push({point:anchor,x:point.x,y:point.y});
        }
        positions.set(item.id, point);
        node.style.transform = 'translate(' + point.x + 'px,' + point.y + 'px) translate(-50%,-50%)';
      }
    });
    positionMonitors(items);leaders.push(...displaced);
    const story=stories.find(s=>s.id===activeStory);
    drawings=story && !hiddenLayers.has('news') && [story.a,story.b].every(normalizePlace)
      ? [{a:project(story.a),b:project(story.b),tint:story.type==='Javob'?'#ffb972':'#80ddff',story}]:[];

  }

  function paintMap() {
    ctx.save();
    ctx.drawImage(atlasBuffer,0,0,layout.width,layout.height);
    ctx.lineWidth = 1.25;
    for(const {a,b,tint,story} of drawings){
      const same=Math.hypot(a.x-b.x,a.y-b.y)<8;
      const mx=(a.x+b.x)/2+(same?40:0),my=Math.min(a.y,b.y)-Math.min(74,Math.abs(b.x-a.x)*.19+32);
      ctx.beginPath();ctx.moveTo(a.x,a.y);ctx.quadraticCurveTo(mx,my,b.x+(same?4:0),b.y);
      ctx.strokeStyle=tint;ctx.lineWidth=2;ctx.setLineDash(story.type==='Javob'?[]:[5,4]);ctx.stroke();ctx.setLineDash([]);
      if(!evidence.hidden){
        ctx.font='600 12px Geist, sans-serif';
        for(const [p,row,offset] of [[a,story.a,-12],[b,story.b,19]]){
          const name=row.source,w=ctx.measureText(name).width+8;
          const x=Math.max(4,Math.min(layout.width-w-4,p.x-w/2));
          ctx.fillStyle='#162e3b';ctx.fillRect(x,p.y+offset-12,w,17);
          ctx.fillStyle=tint;ctx.fillText(name,x+4,p.y+offset);
        }
      }
      for(const p of [a,b]){
        ctx.beginPath();ctx.arc(p.x,p.y,6,0,Math.PI*2);ctx.strokeStyle=tint;ctx.stroke();
      }
      if(story.type==='Javob'){
        const angle=Math.atan2(b.y-my,b.x-mx);ctx.save();ctx.translate(b.x,b.y);ctx.rotate(angle);
        ctx.beginPath();ctx.moveTo(0,0);ctx.lineTo(-11,-4);ctx.lineTo(-11,4);ctx.closePath();ctx.fillStyle=tint;ctx.fill();ctx.restore();
      }
    }
    ctx.restore();
  }

  function refreshAtlas() {
    if(document.hidden || state.page !== 'live' || document.body.classList.contains('floating'))return;
    const {clientWidth:width,clientHeight:height} = earth;
    if(!width || !height) return;
    if(!layout || width!==layout.width || height!==layout.height) {
      setupPixels(width,height);
      dirty = true;
    }
    if(dirty) {
      $('#atlas-zoom').textContent=Math.round(view.zoom*100)+'%';
      const longitude=((view.lon+180)%360+360)%360-180;
      $('#atlas-center').textContent=Math.abs(view.lat).toFixed(2)+'° '+(view.lat<0?'S':'N')+'   '+Math.abs(longitude).toFixed(2)+'° '+(longitude<0?'W':'E');
      updateMarkers();
      drawAtlas();
      dirty = false;
      paintMap();
    }
  }
  setInterval(refreshAtlas, 40);

  function filtered() {
    return [...data.items,...observations].filter(item => filter==='all' || item.kind===filter ||
      (filter==='hazards' && hazards.has(item.kind)) ||
      (filter==='topics' && item.kind==='news' && item.matches?.length));
  }
  function select(item, zoom = false) {
    inspected=item.id;
    selection = item.id;
    if(zoom && Number.isFinite(item.lat)) {
      closeStreet();
      moveTo(item.lat, item.lon, Math.max(1.6,view.zoom));
      $('#hud-position').textContent=item.place || 'Dunyo xaritasi';
    }
    render();
  }
  function safeOpen(url) {
    rpc('hud-open-source',{url}).catch(error => toast(error.message,true));
  }
  function renderDetail(item) {
    const target = $('#hud-detail');
    target.replaceChildren();
    target.dataset.signalKind=item?signalKind(item):'';
    if(!item) {target.append(make('p','Tafsilotlarni ko‘rish uchun signalni tanlang.'));return;}
    const meta = [item.source, item.place, formatDate(item.at,item.date_only?{day:'numeric',month:'short'}:{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'})];
    target.append(make('p',meta.filter(Boolean).join(' · '),'hud-detail-meta'),make('h4',item.title));
    const telegramImage = item.image && /^[A-Za-z0-9+/=]+$/.test(item.image);
    if(telegramImage || item.image_url) {
      const photo = make('img');
      photo.referrerPolicy = 'no-referrer';
      photo.src = telegramImage ? 'data:image/jpeg;base64,' + item.image : item.image_url;
      photo.alt = telegramImage ? 'Telegram xabaridagi rasm' : 'Manbada e’lon qilingan rasm';
      photo.onerror = () => photo.remove();
      target.append(photo);
    }
    target.append(make('p',item.detail || 'Davomini asl manbadan o‘qing.','hud-summary'));
    if(item.original){
      const original=make('details');original.append(make('summary','Asl matn'),make('p',[item.original.title,item.original.detail].filter(Boolean).join(' · ')));
      target.append(original);
    }
    if(item.translation_state)target.append(make('small',item.translation_state==='pending'?'O‘zbekchaga tarjima tayyorlanmoqda…':'Tarjima vaqtincha olinmadi · asl matn'));
    if(item.video_url){const video=make('button','Videoni ochish ↗','button');video.onclick=()=>safeOpen(item.video_url);target.append(video);}
    if(item.matches?.length) target.append(make('p',item.matches.join(' · '),'hud-topics'));
    if(item.url) {
      const open = make('button','Manbani ochish ↗','button');
      open.type = 'button'; open.onclick = () => safeOpen(item.url);
      target.append(open);
    }
  }

  function renderGraph() {
    const panel = $('#hud-knowledge');
    panel.replaceChildren();
    const links = data.relations || [];
    if(!links.length) {
      panel.append(make('p','Xotiradan ajratilgan bog‘lanishlar shu yerda ko‘rinadi.'));
      const button = make('button','Xotiraga ma’lumot qo‘shish','button');
      button.type='button';button.dataset.act='new-memory';panel.append(button);return;
    }
    const grid = make('div','','hud-graph');
    const detail = make('div','','hud-graph-detail');
    const network = make('div','','hud-network');
    const cables = make('canvas');
    cables.setAttribute('aria-hidden','true');
    network.append(cables);
    const names = [...new Set(links.flatMap(link => [link.subject,link.object]))].slice(0,10);
    const points = new Map();
    names.forEach((name,index)=>{
      const theta = 2 * Math.PI * index / names.length - Math.PI/2;
      const point = [50+36*Math.cos(theta),50+36*Math.sin(theta)];
      points.set(name,point);
      const button = make('button',name,'hud-node');
      button.type='button';button.title=name;
      button.style.left=point[0]+'%';button.style.top=point[1]+'%';
      button.onclick=()=>{
        for(const row of grid.children) row.hidden = !row.graphRelation.includes(name);
        draw(name);
        detail.replaceChildren(make('p',name+' bilan bog‘langan manbani tanlang.'));
      };
      network.append(button);
    });
    function draw(active) {
      const {width,height} = network.getBoundingClientRect();
      cables.width = width;
      cables.height = height;
      const pen = cables.getContext('2d');
      for(const link of links) {
        const from = points.get(link.subject), to = points.get(link.object);
        if(!from || !to)continue;
        pen.beginPath();
        pen.moveTo(from[0]/100*width,from[1]/100*height);
        pen.lineTo(to[0]/100*width,to[1]/100*height);
        pen.strokeStyle=active && [link.subject,link.object].includes(active) ? '#89e9fd' : '#597cbb8c';
        pen.stroke();
      }
    }
    for(const relation of links) {
      const button = make('button','','hud-edge');
      button.graphRelation=[relation.subject,relation.object];
      button.type = 'button';
      button.append(make('strong',relation.subject),make('i',relation.predicate),make('strong',relation.object));
      button.onclick = () => {
        detail.replaceChildren(make('strong',relation.title),make('p',relation.evidence));
        if(relation.original){
          const original=make('details');
          original.append(make('summary','Asl dalil'),make('p',relation.original.evidence || relation.original.title ||
            [relation.original.subject,relation.original.predicate,relation.original.object].filter(Boolean).join(' ')));
          detail.append(original);
        }
        if(relation.translation_state)detail.append(make('small',relation.translation_state==='pending'?
          'O‘zbekchaga tarjima tayyorlanmoqda…':'Tarjima vaqtincha olinmadi · asl matn'));
        const source = make('button','Xotiradagi manbani ochish','button');
        source.type='button';source.dataset.act='source-detail';source.dataset.id=relation.source_id;
        detail.append(source);
      };
      grid.append(button);
    }
    const reset = make('button','Barcha bog‘lanishlar','button');
    reset.type='button';reset.onclick=()=>{
      for(const row of grid.children) row.hidden=false;
      detail.replaceChildren();
      draw();
    };
    panel.append(network,reset,grid,detail);
    requestAnimationFrame(()=>draw());
  }

  function render() {
    updateStories();updateHeadlines();
    const graph = filter==='graph';
    const rows = filtered();
    const related = visibleItems();
    if(filter==='all'){
      for(const item of observations)if(!related.some(row=>row.id===item.id))related.push(item);
    }
    const current = rows.find(item=>item.id===selection) || rows[0];
    selection = current?.id;
    document.querySelector('.hud-signals').hidden = graph;
    $('#hud-knowledge').hidden = !graph;
    const key = JSON.stringify([filter, rows, selection, graph ? data.relations : null]);
    if(rowsKey!==key) {
      rowsKey = key;
      if(graph) renderGraph();
      else {
        const list = $('#hud-list');
        const focus = list.contains(document.activeElement) ? document.activeElement.dataset.signal : null;
        list.replaceChildren();
        if(!rows.length) list.append(make('p', filter==='topics' && !data.topics.length
          ? 'Qiziqadigan mavzularingizni sozlamada kiriting.' : 'Bu bo‘limda hozircha signal yo‘q.','hud-empty'));
        for(const item of rows) {
          const button = make('button','','hud-row');
          button.type = 'button';
          button.dataset.signal = item.id;
          button.dataset.signalKind=signalKind(item);
          button.setAttribute('aria-pressed', String(selection === item.id));
          button.style.setProperty('--pin-color',color(item));
          button.append(make('span', (signalLabels[signalKind(item)]||item.topic)+' · '+item.source,'hud-row-meta'),make('strong',item.title));
          button.onclick = () => {select(item,true);window.dispatchEvent(new CustomEvent('world-monitor',{detail:item}));};
          list.append(button);
          if(focus===item.id) button.focus({preventScroll:true});
        }
        renderDetail(current);
      }
    }
    mapItems = current && Number.isFinite(current.lat) && !related.some(item=>item.id===current.id)
      ? [current, ...related] : related;
    mapItems=mapItems.filter(item=>!hiddenLayers.has(item.kind));
    mapItems.sort((a,b)=>Number(b.kind==='broadcast')-Number(a.kind==='broadcast') ||
      Number(a.kind==='flight')-Number(b.kind==='flight'));
    const selected=mapItems.find(item=>item.id===inspected);
    const readout=$('#atlas-inspect');
    readout.hidden=!selected;
    if(selected){
      readout.querySelector('strong').textContent=selected.title;
      const timestamp=Date.parse(selected.at);
      const time=Number.isFinite(timestamp)?new Date(timestamp).toISOString().slice(11,16)+' UTC':'';
      readout.querySelector('small').textContent=[selected.source,time,
        fmt(selected.lat)+'°, '+fmt(selected.lon)+'°'].filter(Boolean).join(' · ');
    }
    for(const input of layerControls){
      const items=[...data.items,...observations].filter(item=>item.kind===input.dataset.layer);
      input.parentNode.querySelector('b').textContent=String(items.length).padStart(2,'0');
    }
    dirty = true;
  }

  async function load(force = false) {
    if(requestRunning && !force)return;
    const environment = state.env;
    const number = ++requestNumber;
    requestRunning = true;
    if(loadedEnv!==environment) {
      loadedEnv=environment;data={items:[],relations:[],topics:[],feeds:{}};render();
    }
    try {
      const refresh = force || Date.now() > nextRefresh;
      if(refresh) status.textContent = 'Manbalar tekshirilmoqda…';
      const result = await rpc('hud-status',{environment,refresh,graph:filter==='graph'});
      if(number !== requestNumber || environment !== state.env)return;
      if(refresh)nextRefresh = Date.now() + 10*60*1000;
      data = {...data,...result,items:(result.items||[]).filter(r=>r.kind!=='news' || publishedToday(r.at))};
      const failed = data.feeds.unavailable || [];
      status.textContent = failed.length ? 'Vaqtincha ulanmagan: ' + failed.join(', ') :
        data.feeds.at ? 'Yangilandi ' + formatDate(data.feeds.at,{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}) : '';
      render();
    } catch(error) {
      if(number === requestNumber)status.textContent = error.message;
    } finally {
      if(number === requestNumber){requestRunning = false;nextPoll = Date.now() + 12000;}
    }
  }
  function update() {
    if(!window.pywebview?.api || state.page!=='live' || document.hidden)return;
    const today = tashkentDay.format(Date.now());
    if (newsDay !== today) {
      newsDay = today;
      data.items = data.items.filter(item => item.kind !== 'news' || publishedToday(item.at));
      nextRefresh = 0;
      nextPoll = 0;
      render();
    }
    if(loadedEnv!==state.env){nextRefresh = 0;load(true);}
    else if(Date.now()>nextPoll) load();
  }
  setInterval(update,1000);
  function init() {
    if(initialized)return;
    initialized=true;
    update();
    rpc('hud-location',{environment:'local',read:true}).then(result => {
      if(!locationLoaded && result.location) {
        location = result.location;
        $('#hud-street').hidden=false;
        // Keep the full atlas visible until the user selects their saved place.
      }
    }).catch(()=>{});
  }
  window.addEventListener('pywebviewready',init);
  if(window.pywebview?.api)init();
  $('#hud-refresh').onclick = () => load(true);
  document.querySelectorAll('[data-hud-filter]').forEach(button => button.onclick = () => {
    filter = button.dataset.hudFilter;
    document.querySelectorAll('[data-hud-filter]').forEach(tab => tab.setAttribute('aria-pressed',String(tab===button)));
    render();
    if(filter==='graph'){ nextPoll=0; load(); }
  });

  let drag;
  canvas.onpointerdown = event => {
    drag = {x:event.clientX, y:event.clientY};
    canvas.setPointerCapture(event.pointerId);
  };
  canvas.onpointermove = event => {
    if(!drag)return;
    const latitude=view.lat+(.5-(event.clientY-canvas.getBoundingClientRect().top)/layout.height)*180/view.zoom;
    const scale = 360 / layout.width / view.zoom / parallelWidth(latitude);
    view.lon = ((view.lon - (event.clientX-drag.x)*scale + 540) % 360) - 180;
    view.lat = Math.max(-80,Math.min(80,view.lat + (event.clientY-drag.y)*180/layout.height/view.zoom));
    drag = {x:event.clientX,y:event.clientY};
    $('#hud-position').textContent = 'Dunyo xaritasi';
    dirty = true;
  };
  canvas.onlostpointercapture = () => {drag = null;};
  function zoomBy(factor, x=.5, y=.5){
    const zoom=Math.max(1,Math.min(36,view.zoom*factor));
    if(zoom===view.zoom)return;
    const latitude=view.lat+(.5-y)*180/view.zoom;
    view.lon=((view.lon+(x-.5)*360*(1/view.zoom-1/zoom)/parallelWidth(latitude)+540)%360)-180;
    view.lat=Math.max(-85,Math.min(85,view.lat-(y-.5)*180*(1/view.zoom-1/zoom)));
    view.zoom=zoom;dirty=true;
    refreshAtlas();
  }
  canvas.addEventListener('wheel',e=>{
    e.preventDefault();const bounds=canvas.getBoundingClientRect();
    zoomBy(e.deltaY<0?1.22:1/1.22,(e.clientX-bounds.left)/bounds.width,(e.clientY-bounds.top)/bounds.height);
  },{passive:false});
  $('#map-in').onclick=()=>zoomBy(1.5);
  $('#map-out').onclick=()=>zoomBy(1/1.5);
  canvas.onkeydown=e=>{
    const delta={ArrowLeft:[-15,0],ArrowRight:[15,0],ArrowUp:[0,10],ArrowDown:[0,-10]}[e.key];
    if(!delta)return;
    e.preventDefault();moveTo(Math.max(-85,Math.min(85,view.lat+delta[1]/view.zoom)),view.lon+delta[0]/view.zoom,view.zoom);
  };
  $('#hud-region').onclick=()=>{closeStreet();$('#hud-position').textContent='O‘zbekiston';moveTo(uzbekistanView.lat,uzbekistanView.lon,uzbekistanView.zoom);};
  $('#map-expand').onclick=()=>{
    const panel=$('.atlas-panel'),large=panel.classList.toggle('expanded');
    $('#map-expand').textContent=large?'Yig‘ish':'Kengaytirish';
    $('#map-expand').setAttribute('aria-pressed',String(large));
  };
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape' && !$('#media-dialog').open && $('.atlas-panel').classList.contains('expanded'))$('#map-expand').click();
  });
  $('#hud-world').onclick = () => {
    inspected=null;$('#atlas-inspect').hidden=true;
    closeStreet();
    $('#hud-position').textContent = 'Dunyo xaritasi';
    moveTo(worldView.lat,worldView.lon,worldView.zoom);
  };
  function openSettings() {
    settingsStatus.textContent='';
    $('#hud-topics').value=data.topics.join(', ');
    for(const key of ['label','lat','lon'])locationForm.elements[key].value=location?.[key] ?? '';
    $('#hud-clear-location').hidden = !location;
    if(!dialog.open)dialog.showModal();
    rpc('setup-status',{environment:'local'}).then(result => {
      $('#hud-bot-restart').hidden = !result.bot || !!result.bot_vps;
      $('#hud-bot-status').textContent = result.bot_vps ? 'Bot VPS’da ishlash uchun sozlangan.' :
        result.bot ? (result.bot_running ? 'Mahalliy bot ishlayapti.' : 'Mahalliy bot to‘xtatilgan.') : '';
    }).catch(error => {$('#hud-bot-status').textContent=error.message;});
  }
  function showHome() {
    if(!location){openSettings();return;}
    closeStreet();
    $('#hud-position').textContent = location.label + ' · ' + fmt(location.lat) + ', ' + fmt(location.lon);
    moveTo(location.lat,location.lon,3.2);
  }
  $('#hud-options').onclick = openSettings;
  $('#hud-bot-restart').onclick = async event => {
    const button=event.currentTarget;
    button.disabled=true;
    try {
      await rpc('setup-bot-restart',{environment:'local'});
      $('#hud-bot-status').textContent='Mahalliy botga ishga tushirish buyrug‘i yuborildi.';
    } catch(error){$('#hud-bot-status').textContent=error.message;}
    finally{button.disabled=false;}
  };
  $('#hud-locate').onclick = showHome;
  function closeStreet() {
    streetRequest++;
    street.hidden=true;
    street.replaceChildren();
    earth.classList.remove('street-open');
  }
  $('#hud-street').onclick = async () => {
    if(!location)return;
    const request=++streetRequest;
    try {
      const {image} = await rpc('hud-street',{environment:'local'});
      if(request!==streetRequest)return;
      const map = make('img');
      map.src='data:image/png;base64,'+image;
      map.alt=location.label+' atrofidagi ko‘chalar';
      const marker=make('span','','hud-address-pin');
      marker.setAttribute('aria-hidden','true');
      const source=make('button','© OpenStreetMap contributors','button');
      source.type='button';source.onclick=()=>safeOpen('https://www.openstreetmap.org/copyright');
      const more=make('button','Xaritani ochish ↗','button hud-street-more');
      more.type='button';more.onclick=()=>safeOpen('https://www.openstreetmap.org/?mlat='+location.lat+
        '&mlon='+location.lon+'#map=18/'+location.lat+'/'+location.lon);
      street.replaceChildren(map,marker,source,more);
      street.hidden=false;
      earth.classList.add('street-open');
    } catch(error){if(request===streetRequest)toast(error.message,true);}
  };

  async function savePlace(args) {
    try {
      const result = await rpc('hud-location',{...args,environment:'local'});
      locationLoaded=true;
      location=result.location;
      $('#hud-street').hidden=!location;
      dialog.close();
      if(location)showHome();else $('#hud-world').click();
    } catch(error){settingsStatus.textContent=error.message;}
  }
  locationForm.onsubmit = event => {
    event.preventDefault();
    savePlace(Object.fromEntries(new FormData(locationForm)));
  };
  $('#hud-clear-location').onclick = () => savePlace({clear:true});
  $('#hud-detect').onclick = () => {
    if(!navigator.geolocation) {
      settingsStatus.textContent='Bu qurilmada joylashuvni aniqlash imkoni yo‘q. Koordinatalarni kiriting.';
      return;
    }
    settingsStatus.textContent='Joylashuv aniqlanmoqda…';
    navigator.geolocation.getCurrentPosition(({coords}) => {
      locationForm.elements.lat.value=coords.latitude.toFixed(5);
      locationForm.elements.lon.value=coords.longitude.toFixed(5);
      settingsStatus.textContent='Aniqlik taxminan '+Math.round(coords.accuracy)+' metr. Joyni saqlashingiz mumkin.';
    },() => {
      settingsStatus.textContent='Qurilma joylashuvi olinmadi. Koordinatalarni qo‘lda kiriting.';
    },{enableHighAccuracy:true,timeout:8000});
  };
  $('#hud-topics-form').onsubmit = async event => {
    event.preventDefault();
    try {
      const result = await rpc('hud-topics',{topics:$('#hud-topics').value});
      data.topics=result.topics;await load();settingsStatus.textContent='Mavzular saqlandi.';
    } catch(error){settingsStatus.textContent=error.message;}
  };
})();
