(() => {
  const stations=[
    ['senat','Oliy Majlis Senati','Toshkent',41.31,69.28,'','https://www.youtube.com/@senatuzb/streams'],
    ['palata','Qonunchilik palatasi','Toshkent',41.31,69.28,'','https://www.youtube.com/@OliyMajlisQonunchilikpalatasi/streams'],
    ['assemblee','Fransiya Milliy majlisi','Parij',48.86,2.32,'','https://videos.assemblee-nationale.fr/direct.1'],
    ['ebs','Yevrokomissiya · EbS','Bryussel',50.84,4.38,'https://streams.prd.commavservices.eu/live/ebs/index.m3u8','https://audiovisual.ec.europa.eu/en/ebs/live'],
    ['house','AQSH Vakillar palatasi','Vashington',38.89,-77.01,'','https://live.house.gov/'],
    ['bundestag','Bundestag · parlament TV','Berlin',52.52,13.38,'','https://www.bundestag.de/mediathek/parlamentsfernsehen'],
    ['un-tv','BMT majlislari','Nyu-York',40.75,-73.97,'','https://webtv.un.org/en'],
    ['ebs-plus','Yevrokomissiya · EbS+','Bryussel',50.84,4.38,'https://streams.prd.commavservices.eu/live/ebsplus/index.m3u8','https://audiovisual.ec.europa.eu/en/ebs/live'],
    ['pbs-politics','PBS NewsHour · Siyosat','Vashington',38.90,-77.05,'','https://www.pbs.org/newshour/politics']
  ];
  const channels=stations.map(([id,title,place,lat,lon,stream,url])=>({id,title,place,lat,lon,kind:'broadcast',url,
    topic:'Siyosiy video',source:title,detail:place+' · majlislar va siyosiy xabarlar',embedded:!!stream || ['house','assemblee'].includes(id)}));
  document.querySelectorAll('[data-symbol]').forEach(node=>node.innerHTML=icon(node.dataset.symbol));
  const clock=$('#atlas-clock');
  function updateClock(){
    if(state.page==='live' && !document.hidden)clock.textContent='UTC '+new Date().toISOString().slice(11,19);
  }
  updateClock();setInterval(updateClock,1000);
  const railPreviews = new Map();
  for(const channel of channels){
    const row=document.createElement('button');
    row.type='button';
    const name=document.createElement('strong'),city=document.createElement('small');
    name.textContent=channel.title;city.textContent=channel.place;
    row.innerHTML=icon('play');row.append(name,city);
    const preview = document.createElement('canvas');
    preview.width = 160;
    preview.height = 90;
    preview.hidden = true;
    preview.setAttribute('aria-hidden', 'true');
    row.append(preview);
    railPreviews.set(channel.id, preview);
    row.onclick=()=>openMonitor(channel);
    $('#station-list').append(row);
  }
  function openMonitor(item){
    window.dispatchEvent(new CustomEvent('world-monitor',{detail:item}));
  }
  const selector=$('#broadcast-channel'), wall=$('#media-dialog'), toggle=$('#broadcast-toggle');
  const cameraMonitor = $('#camera-monitor'), homeMonitor = $('#home-camera-monitor');
  selector.replaceChildren(...channels.map(ch=>new Option(ch.title,ch.id)));
  const placeholder=$('#world-video'), slot=placeholder.parentNode;
  const media=channels.map((channel,i)=>{
    const video=i?document.createElement('video'):placeholder;
    video.muted=true;video.playsInline=true;video.preload='none';video.controls=true;
    video.setAttribute('aria-label',channel.title+' jonli efiri');
    if(i){video.hidden=true;slot.prepend(video);}
    return {video,stream:stations[i][5],player:null,started:false,paused:false,retryAt:0};
  });
  for(const [i,m] of media.entries()){
    const tracks=m.video.textTracks;
    const attach=track=>{
      if(!['subtitles','captions'].includes(track.kind))return;
      track.mode='hidden';
      track.addEventListener('cuechange',()=>{
        if(!m.started || m.paused || m.video.paused || state.page!=='live')return;
        const words=Array.from(track.activeCues||[],cue=>(cue.text||'').replace(/<[^>]*>/g,'')).join(' ').trim();
        if(words)window.dispatchEvent(new CustomEvent('broadcast-caption',{detail:{
          channel:channels[i],text:words,language:(track.language||'').split('-')[0]
        }}));
      });
    };
    tracks.addEventListener('addtrack',e=>attach(e.track));
  }
  let hlsLoader;
  function loadHls(){
    if(window.Hls) return Promise.resolve(window.Hls);
    if(!hlsLoader) hlsLoader = new Promise((resolve,reject)=>{
      const script=document.createElement('script');
      script.src='hls.min.js';
      script.onload=()=>resolve(window.Hls);
      script.onerror=()=>{script.remove();hlsLoader=null;reject(new Error('HLS yuklanmadi'));};
      document.head.append(script);
    });
    return hlsLoader;
  }
  function release(m){
    m.started=false;
    m.request=null;
    m.player?.destroy();m.player=null;
    m.video.pause();m.video.removeAttribute('src');m.video.load();
  }
  async function start(m){
    if(!m.stream || m.started || m.paused || Date.now()<m.retryAt)return;
    m.started=true;
    const request=Symbol();
    m.request=request;
    const failed=()=>{
      if(m.request!==request)return;
      m.retryAt=Date.now()+90000;release(m);
    };
    const begin=()=>{if(m.request===request)m.video.play().catch(error=>{if(error.name!=='AbortError')failed();});};
    m.video.onerror=failed;
    if(m.video.canPlayType('application/vnd.apple.mpegurl')){
      m.video.src=m.stream;begin();return;
    }
    let Hls;
    try { Hls=await loadHls(); }
    catch { failed();return; }
    if(m.request!==request)return;
    if(Hls?.isSupported()){
      const hls=new Hls({enableWorker:false,startLevel:0,capLevelToPlayerSize:true,maxBufferLength:10});
      m.player=hls;
      hls.on(Hls.Events.SUBTITLE_TRACKS_UPDATED,()=>{
        if(hls.subtitleTracks.length){
          const index=hls.subtitleTracks.findIndex(t=>/^(uz|en|ru|kk)/.test(t.lang||''));
          hls.subtitleDisplay=false;hls.subtitleTrack=Math.max(0,index);
        }
      });
      hls.on(Hls.Events.ERROR,(_,error)=>{if(error.fatal && m.player===hls)failed();});
      hls.on(Hls.Events.MANIFEST_PARSED,begin);hls.loadSource(m.stream);hls.attachMedia(m.video);
    }else failed();
  }
  function selectChannel(idx){
    if(idx<0)return;
    selector.selectedIndex=idx;$('#media-title').textContent=channels[idx].title;$('#broadcast-state').textContent='Manba tekshirilmoqda · '+channels[idx].place;$('#broadcast-caption').textContent='Subtitr kutilmoqda';
    const official=stations[idx][6];
    $('#official-tv').hidden=!official;
    $('#official-tv').onclick=()=>rpc('hud-open-source',{url:official}).catch(e=>toast(e.message,true));
    media.forEach((m,i)=>{
      m.video.hidden=i!==idx || !m.stream;
      if (i !== idx) m.video.muted = true;
    });
    toggle.hidden=!media[idx].stream;
    $('#broadcast-caption').hidden=!media[idx].stream;
    media[idx].paused=false;media[idx].retryAt=0;start(media[idx]);
  }
  const pendingCaptions=new Map();
  window.addEventListener('broadcast-caption',e=>{
    const {channel,text,language}=e.detail;
    if(channel.id!==channels[selector.selectedIndex]?.id)return;
    if(language==='uz'){$('#broadcast-caption').textContent=text;return;}
    const now=Date.now();
    // Keep a cue long enough for the local translator, even if several cues arrive per second.
    const pending=pendingCaptions.get(channel.id);
    if(!pending)pendingCaptions.set(channel.id,{next:{text,language,at:now}});
    else pending.next={text,language,at:now};
    if(!pending)$('#broadcast-caption').textContent='Subtitr tarjima qilinmoqda…';
  });
  let pollingCaption=false;
  setInterval(async()=>{
    const id=channels[selector.selectedIndex]?.id,pending=pendingCaptions.get(id);
    if(!pending || pollingCaption || !wall.open || slot.hidden || !media[selector.selectedIndex]?.started)return;
    if(!pending.current){pending.current=pending.next;pending.next=null;}
    const cue=pending.current;
    if(!cue)return;
    if(Date.now()-cue.at>45000){pending.current=null;return;}
    pollingCaption=true;
    try{
      const result=await rpc('hud-caption-uz',{text:cue.text,language:cue.language});
      if(result?.status!=='pending'){
        if(id===channels[selector.selectedIndex]?.id && wall.open && !slot.hidden)
          $('#broadcast-caption').textContent=result?.status?'Asl subtitr · '+cue.text:result.text;
        pending.current=null;
      }
    }catch{}finally{pollingCaption=false;}
  },1100);
  selector.onchange=()=>selectChannel(selector.selectedIndex);
  toggle.onclick=()=>{
    const m=media[selector.selectedIndex];
    if(m.started){m.paused=true;release(m);}else{m.paused=false;m.retryAt=0;start(m);}
  };
  let cameraMedia;
  function clearCameraPlayer(){
    if(cameraMedia){release(cameraMedia);cameraMedia=null;}
    $('#regional-camera-video').hidden=true;
    $('.camera-frame').hidden=false;
  }
  $('#monitor-close').onclick=()=>wall.close();
  wall.addEventListener('close', () => {
    clearCameraPlayer();
    for (const {video} of media) video.muted = true;
    $('#home-camera-image').removeAttribute('src');
  });
  wall.addEventListener('click', event => {
    if (event.target === wall) wall.close();
  });
  setInterval(()=>{
    const active=!document.hidden && state.page==='live' && !document.body.classList.contains('floating');
    channels.forEach((ch,i)=>{
      const m=media[i], thumb=document.querySelector('[data-channel-preview="'+ch.id+'"]');
      const selected=wall.open && !slot.hidden && selector.selectedIndex===i;
      const visible=thumb && !thumb.parentNode.hidden && !thumb.closest('button').hidden &&
        $('#hud-earth').offsetHeight && $('#hud-street-view').hidden;
      if(!m.stream){
        if(thumb)thumb.parentNode.querySelector('.map-type').textContent='VIDEO MANBA';
        if(selected)$('#broadcast-state').textContent='Siyosiy chiqishlar · rasmiy sahifa';
        return;
      }
      if(!active || (!visible && !selected)){
        if(m.started)release(m);
        return;
      }
      start(m);
      const playing=m.video.readyState>=2 && !m.video.paused;
      const label=playing?'JONLI':m.paused?'PAUZA':m.retryAt>Date.now()?'ULANMADI':'ULANMOQDA';
      const rail = railPreviews.get(ch.id);
      if(thumb){
        thumb.hidden=!playing;
        thumb.parentNode.querySelector('.map-type').textContent=label;
        if(playing)thumb.getContext('2d').drawImage(m.video,0,0,thumb.width,thumb.height);
      }
      if (playing) {
        rail.getContext('2d').drawImage(m.video, 0, 0, rail.width, rail.height);
        rail.hidden = false;
      }
      if(selected){
        $('#broadcast-state').textContent=label+' · '+ch.place;
        toggle.textContent=m.started?'To‘xtatish':'Efirni ochish';
      }
    });
  },350);

  const camera=$('#camera-choice'), img=$('#camera-image'), flights=$('#flight-list');
  let items=[],busy=false,next=0;
  function timeLabel(item){
    if(item.preview)return 'Kurort surati · efirni tekshirish';
    const time=Date.parse(item.at);
    if(!Number.isFinite(time))return '';
    const age=Math.max(0,Math.floor((Date.now()-time)/60000));
    return (item.captured?'Kadr olindi ':'')+new Date(time).toLocaleTimeString('uz-UZ',{hour:'2-digit',minute:'2-digit'})+
      (age>=5?' · '+age+' daqiqa oldin':'');
  }
  function showCamera(){
    const item=items.find(row=>row.id===camera.value);
    const stream=item?.live_url, video=$('#regional-camera-video');
    const showPlayer=!!stream && wall.open && !cameraMonitor.hidden;
    if(cameraMedia && (!showPlayer || cameraMedia.stream!==stream))clearCameraPlayer();
    if(showPlayer && !cameraMedia){
      cameraMedia={video,stream,started:false,paused:false,retryAt:0};
      video.hidden=false;start(cameraMedia);
    }
    const ready=showPlayer && video.readyState>=2;
    $('.camera-frame').hidden=ready;
    video.hidden=!ready;
    video.onemptied=()=>{video.hidden=true;$('.camera-frame').hidden=false;};
    video.onloadeddata=()=>{if(cameraMedia && wall.open){$('.camera-frame').hidden=true;video.hidden=false;}};
    $('#official-camera').hidden=!item?.url;
    $('#official-camera').onclick=()=>rpc('hud-open-source',{url:item.url}).catch(e=>toast(e.message,true));
    img.hidden=!item;
    if(!item){img.removeAttribute('src');$('#camera-time').textContent='Kadr mavjud emas';return;}
    if (wall.open && !cameraMonitor.hidden) $('#media-title').textContent = item.title;
    if(img.getAttribute('src')!==item.image_url)img.src=item.image_url;
    img.alt=item.title;
    $('#camera-time').textContent=item.source+' · '+timeLabel(item);
  }
  camera.onchange=showCamera;
  img.onerror=()=>{img.hidden=true;$('#camera-time').textContent='Kadrni yuklab bo‘lmadi';};
  $('#atlas-cameras').onclick = () => openMonitor(items.find(row => row.id === camera.value) ||
    {kind:'camera', id:'', title:'Ochiq kameralar'});
  $('#atlas-broadcasts').onclick = () => {
    const selected = selector.selectedIndex;
    const playable = media.findIndex(item => item.stream);
    openMonitor(channels[media[selected]?.stream ? selected : playable] || channels[0]);
  };
  window.addEventListener('world-monitor',e=>{
    const item=e.detail;
    if(item.kind!=='broadcast' && item.kind!=='camera')return;
    slot.hidden=item.kind!=='broadcast';cameraMonitor.hidden=item.kind!=='camera';homeMonitor.hidden=true;
    $('#media-title').textContent=item.title;
    if (!wall.open) wall.showModal();
    if(item.kind==='broadcast'){clearCameraPlayer();selectChannel(channels.findIndex(ch=>ch.id===item.id));}
    else {camera.value=item.id;showCamera();}
  });
  window.addEventListener('home-camera-preview', event => {
    slot.hidden = cameraMonitor.hidden = true;
    homeMonitor.hidden = false;
    $('#media-title').textContent = event.detail.name;
    $('#home-camera-image').alt = event.detail.name;
    if (!wall.open) wall.showModal();
  });
  function renderCameras(cameras){
    const shelf=$('#camera-shelf');
    const focusId=shelf.contains(document.activeElement) && document.activeElement.dataset.camera;
    const scroll=shelf.scrollTop;
    shelf.replaceChildren();
    if(!cameras.length){
      const empty=document.createElement('p');empty.className='rail-empty';
      empty.textContent='Kamera manbalaridan kadr olinmadi.';shelf.append(empty);
    }
    for(const item of cameras){
      const card=document.createElement('button'), frame=document.createElement('img');
      const title=document.createElement('strong'),caption=document.createElement('small');
      card.type='button';card.dataset.camera=item.id;
      frame.loading='lazy';frame.alt='';frame.referrerPolicy='no-referrer';
      frame.onerror=()=>{frame.hidden=true;caption.textContent=item.source+' · Kadr ochilmadi';};
      frame.src=item.image_url;title.textContent=item.title;
      caption.textContent=item.source+' · '+timeLabel(item);
      card.append(frame,title,caption);card.onclick=()=>openMonitor(item);
      shelf.append(card);
      if(focusId===item.id)card.focus({preventScroll:true});
    }
    shelf.scrollTop=scroll;
  }
  function paint(result){
    for(const [id,field] of [['house','house_stream'],['assemblee','assemblee_stream']]){
      if(!Object.hasOwn(result,field))continue;
      const index=channels.findIndex(ch=>ch.id===id), m=media[index];
      if(m.stream!==result[field]){
        if(m.started)release(m);
        m.stream=result[field];m.retryAt=0;
        if(wall.open && !slot.hidden && selector.selectedIndex===index)selectChannel(index);
      }
    }
    const failed=new Set(result.unavailable||[]);
    const cached=items.filter(row=>failed.has(row.feed) || failed.has('Ommaviy manbalar'));
    items=[...(result.items||[]),...cached];
    renderCameras(items.filter(i=>i.kind==='camera'));
    const previous=camera.value;
    camera.replaceChildren(...items.filter(i=>i.kind==='camera').map(i=>new Option(i.title,i.id)));
    if(items.some(i=>i.id===previous))camera.value=previous;
    showCamera();
    flights.replaceChildren();
    const routes=items.filter(i=>i.kind==='flight');
    for(const item of routes){
      const btn=document.createElement('button');btn.type='button';
      btn.textContent=item.title+' · '+item.place;
      btn.title=item.detail+' · '+timeLabel(item);btn.onclick=()=>window.dispatchEvent(new CustomEvent('world-focus',{detail:item}));
      flights.append(btn);
    }
    if(!routes.length)flights.textContent='Hozircha reys ma’lumoti olinmadi.';
    $('#feed-health').textContent='ADSB.lol · '+routes.length+' kuzatuv'+
      (result.unavailable?.length?' · Ulanmadi: '+result.unavailable.join(', '):'');
    window.dispatchEvent(new CustomEvent('world-data',{detail:[...channels,...items]}));
  }
  async function tick(){
    if(document.hidden || state.page!=='live' || document.body.classList.contains('floating')){
      return;
    }
    if(!window.pywebview?.api || busy || Date.now()<next)return;
    busy=true;
    try {paint(await rpc('hud-observations',{environment:'local'}));}
    catch {paint({items:[],unavailable:['Ommaviy manbalar']});}
    finally {busy=false;next=Date.now()+90000;}
  }
  // The channel catalogue is available while the first observation request is pending.
  setTimeout(()=>window.dispatchEvent(new CustomEvent('world-data',{detail:channels})),0);
  setInterval(tick,1000);
})();
