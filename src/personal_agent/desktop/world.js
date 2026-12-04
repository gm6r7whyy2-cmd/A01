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
    ['pbs-politics','PBS NewsHour · Siyosat','Vashington',38.90,-77.05,'','https://www.pbs.org/newshour/politics'],
    ['nasa-iss','NASA · ISS jonli kamera','Hyuston',29.55,-95.09,'','https://esrs.jsc.nasa.gov/ESRS/HDEV/','Texnologiya'],
    ['dw-live','DW News','Bonn',50.72,7.12,'','https://www.youtube.com/@dwnews/live','Jahon yangiliklari'],
    ['france24-live','France 24 English','Parij',48.83,2.26,'','https://www.youtube.com/@France24_en/live','Jahon yangiliklari'],
    ['aljazeera-live','Al Jazeera English','Doha',25.31,51.51,'','https://www.aljazeera.com/live','Jahon yangiliklari'],
    ['trt-world','TRT World','Istanbul',41.03,28.98,'https://tv-trtworld.medya.trt.com.tr/master.m3u8','https://www.trtworld.com/video/tv','Jahon yangiliklari'],
    ['tv-brasil','TV Brasil','Brazilia',-15.79,-47.88,'https://tvbrasil-stream.ebc.com.br/index.m3u8','https://tvbrasil.ebc.com.br/webtv','Ommaviy efir']
  ];
  const channels=stations.map(([id,title,place,lat,lon,stream,url,topic='Siyosat'])=>({
    id,title,place,lat,lon,kind:'broadcast',url,topic,source:title,
    detail:place+' · '+(id==='nasa-iss'?'NASA boshqaruv markazi':topic),
    embedded:!!stream || ['house','assemblee'].includes(id), liveChannel:!!stream || ['house','assemblee','nasa-iss','dw-live','france24-live','aljazeera-live'].includes(id)
  }));
  document.querySelectorAll('[data-symbol]').forEach(node=>node.innerHTML=icon(node.dataset.symbol));
  const clock=$('#atlas-clock');
  function updateClock(){
    if(state.page==='live' && !document.hidden)clock.textContent='UTC '+new Date().toISOString().slice(11,19);
  }
  updateClock();setInterval(updateClock,1000);
  const railPreviews = new Map(), stationList=$('#station-list');
  const stationFilters=[...document.querySelectorAll('[data-station-filter]')];
  const videoCode=/^[A-Za-z0-9_-]{11}$/;
  function withPoster(item){
    return videoCode.test(item.video_id || '') ? {...item,embedded:true,
      poster:'https://i.ytimg.com/vi/'+item.video_id+'/mqdefault.jpg'} : item;
  }
  let stationFilter='all', stationKey='', recentVideos=[], videoFeedsLoaded=false;
  function renderStations(){
    const choices=[...channels,...recentVideos];
    const live=channels.filter(ch=>ch.liveChannel);
    const shown=stationFilter==='live'?live:
      stationFilter==='tech'?[...channels.filter(ch=>ch.topic==='Texnologiya'),...recentVideos]:
      [...live.slice(0,2),...recentVideos.slice(0,4),...live.slice(2),...recentVideos.slice(4),...channels.filter(ch=>!ch.liveChannel)];
    const empty=$('#station-empty');
    empty.hidden=stationFilter!=='tech' || !!recentVideos.length;
    empty.textContent=videoFeedsLoaded?'Oxirgi 72 soat uchun texnologiya videosi hozircha topilmadi.':'Texnologiya videolari tekshirilmoqda…';
    const key=JSON.stringify([stationFilter,choices.map(({id,video_id,title})=>[id,video_id,title])]);
    if(key===stationKey)return;
    stationKey=key;
    const selected=selector.value;
    selector.replaceChildren(...choices.map(ch=>new Option(ch.recent?ch.source+' · '+ch.title:ch.title,ch.id)));
    if(choices.some(ch=>ch.id===selected))selector.value=selected;
    const scroll=stationList.scrollLeft;
    const focus=stationList.contains(document.activeElement)?document.activeElement.dataset.station:null;
    railPreviews.clear();stationList.replaceChildren();
    for(const item of shown){
      const row=document.createElement('button'), picture=document.createElement('span');
      const name=document.createElement('strong'), meta=document.createElement('small');
      row.type='button';row.className='station-card';row.dataset.station=item.id;
      row.dataset.videoStyle=item.topic==='Texnologiya'?'tech':'live';
      name.textContent=item.title;
      meta.textContent=item.recent ? item.source+' · '+formatDate(item.at,{day:'numeric',month:'short'}) :
        item.place+' · '+(item.liveChannel?'Efir':item.topic);
      picture.className='station-picture';picture.innerHTML=icon('play');
      if(item.poster){
        const img=document.createElement('img');
        img.loading='lazy';img.alt='';img.src=item.poster;img.onerror=()=>img.remove();
        picture.append(img);
      }else if(item.embedded){
        const preview=document.createElement('canvas');
        preview.width=192;preview.height=108;preview.hidden=true;
        preview.setAttribute('aria-hidden','true');
        picture.append(preview);railPreviews.set(item.id,preview);
      }
      row.append(picture,name,meta);row.onclick=()=>openMonitor(item);
      stationList.append(row);
      if(focus===item.id)row.focus({preventScroll:true});
    }
    stationList.scrollLeft=scroll;
  }
  for(const button of stationFilters)button.onclick=()=>{
    stationFilter=button.dataset.stationFilter;
    for(const control of stationFilters)control.setAttribute('aria-pressed',String(control===button));
    renderStations();stationList.scrollLeft=0;
  };
  function openMonitor(item){
    window.dispatchEvent(new CustomEvent('world-monitor',{detail:item}));
  }
  const selector=$('#broadcast-channel'), wall=$('#media-dialog'), toggle=$('#broadcast-toggle'), embed=$('#broadcast-embed');
  const cameraMonitor = $('#camera-monitor'), homeMonitor = $('#home-camera-monitor');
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
  async function start(m, onFailure){
    if(!m.stream || m.started || m.paused || Date.now()<m.retryAt)return;
    m.started=true;
    const request=Symbol();
    m.request=request;
    const failed=()=>{
      if(m.request!==request)return;
      m.retryAt=Date.now()+90000;release(m);
      onFailure?.();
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
  function clearEmbed(){
    embed.hidden=true;embed.replaceChildren();
  }
  function selectChannel(item){
    if(!item)return;
    const idx=channels.findIndex(ch=>ch.id===item.id);
    const official=item.url;
    selector.value=item.id;
    $('#media-title').textContent=item.title;
    $('#broadcast-caption').textContent='Subtitr kutilmoqda';
    $('#official-tv').hidden=!official;
    $('#official-tv').onclick=()=>rpc('hud-open-source',{url:official}).catch(e=>toast(e.message,true));
    media.forEach((m,i)=>{
      m.video.hidden=i!==idx || !m.stream;
      if (i !== idx) m.video.muted = true;
    });
    const selected=media[idx];
    toggle.hidden=!selected?.stream;
    $('#broadcast-caption').hidden=!selected?.stream;
    clearEmbed();
    if(videoCode.test(item.video_id || '')){
      const player=document.createElement('iframe');
      player.title=item.title;
      player.allow='autoplay; encrypted-media; picture-in-picture; fullscreen';
      player.allowFullscreen=true;
      player.referrerPolicy='strict-origin-when-cross-origin';
      player.sandbox='allow-scripts allow-same-origin allow-presentation allow-popups allow-popups-to-escape-sandbox';
      player.src='https://www.youtube-nocookie.com/embed/'+item.video_id+'?autoplay=1&mute=1&playsinline=1&rel=0';
      embed.append(player);embed.hidden=false;
    }
    $('#broadcast-state').textContent=[item.source, item.place,
      item.recent?formatDate(item.at,{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}):
        selected?.stream?'Efir ulanmoqda':item.video_id?'Jonli efir':'Rasmiy video sahifasi'].filter(Boolean).join(' · ');
    if(selected?.stream){
      selected.paused=false;selected.retryAt=0;start(selected);
    }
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
  selector.onchange=()=>selectChannel([...channels,...recentVideos].find(ch=>ch.id===selector.value));
  toggle.onclick=()=>{
    const m=media[selector.selectedIndex];
    if(!m?.stream)return;
    if(m.started){m.paused=true;release(m);}else{m.paused=false;m.retryAt=0;start(m);}
  };
  const camera=$('#camera-choice'), img=$('#camera-image'), flights=$('#flight-list');
  const cameraVideo=$('#regional-camera-video'), cameraEmbed=$('#camera-embed');
  const cameraStatus=$('#camera-time'), cameraFrame=cameraMonitor.querySelector('.camera-frame');
  let items=[], busy=false, next=0, cameraMedia, cameraKey;
  function clearCameraPlayer(){
    cameraVideo.onplaying=null;
    if(cameraMedia){release(cameraMedia);cameraMedia=null;}
    cameraVideo.hidden=true;
    cameraEmbed.hidden=true;
    cameraEmbed.replaceChildren();
    cameraFrame.hidden=false;
  }
  $('#monitor-close').onclick=()=>wall.close();
  wall.addEventListener('close', () => {
    clearCameraPlayer();
    clearEmbed();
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
      const rail=railPreviews.get(ch.id);
      const visible=thumb && !thumb.parentNode.hidden && !thumb.closest('button').hidden &&
        $('#hud-earth').offsetHeight && $('#hud-street-view').hidden;
      if(!m.stream){
        if(thumb)thumb.parentNode.querySelector('.map-type').textContent='Video manbasi';
        return;
      }
      if(!active || (!visible && !selected)){
        if(m.started)release(m);
        if(thumb)thumb.hidden=true;
        if(rail)rail.hidden=true;
        return;
      }
      start(m);
      const playing=m.video.readyState>=2 && !m.video.paused;
      const label=playing?'JONLI':m.paused?'PAUZA':m.retryAt>Date.now()?'ULANMADI':'ULANMOQDA';
      if(thumb){
        thumb.hidden=!playing;
        thumb.parentNode.querySelector('.map-type').textContent=label;
        if(playing)thumb.getContext('2d').drawImage(m.video,0,0,thumb.width,thumb.height);
      }
      if (rail) {
        rail.hidden=!playing;
        if(playing)rail.getContext('2d').drawImage(m.video,0,0,rail.width,rail.height);
      }
      if(selected){
        $('#broadcast-state').textContent=label+' · '+ch.place;
        toggle.textContent=m.started?'To‘xtatish':'Efirni ochish';
      }
    });
  },350);

  function timeLabel(item){
    if(item.preview)return 'Kurort surati';
    const time=Date.parse(item.at);
    if(!Number.isFinite(time))return '';
    const age=Math.max(0,Math.floor((Date.now()-time)/60000));
    return (item.captured?'Kadr olindi ':'')+new Date(time).toLocaleTimeString('uz-UZ',{hour:'2-digit',minute:'2-digit'})+
      (age>=5?' · '+age+' daqiqa oldin':'');
  }
  function cameraLabel(item){
    return timeLabel(item) || (item.image_url ? 'So‘nggi kadr' : 'Kadr mavjud emas');
  }
  function cameraPlayerUrl(item){
    if(!item.player_url)return '';
    const url=new URL(item.player_url);
    return url.origin==='https://g2.ipcamlive.com' && url.pathname==='/player/player.php' ? url.href : '';
  }
  function showCamera(){
    if(!wall.open || cameraMonitor.hidden)return;
    const item=items.find(row=>row.id===camera.value);
    const official=$('#official-camera');
    official.hidden=!item?.url;
    official.textContent=item?.source_live?'Jonli efirni manbada ochish ↗':'Kamera sahifasini ochish ↗';
    official.onclick=item?.url ? ()=>rpc('hud-open-source',{url:item.url}).catch(e=>toast(e.message,true)) : null;
    if(!item){
      clearCameraPlayer();img.hidden=true;img.removeAttribute('src');
      cameraStatus.textContent='Kamera mavjud emas';return;
    }
    $('#media-title').textContent=item.title;
    img.alt=item.title;
    if(!item.image_url){img.hidden=true;img.removeAttribute('src');}
    else if(img.getAttribute('src')!==item.image_url){img.hidden=false;img.src=item.image_url;}

    const stream=item.live_url, embedUrl=cameraPlayerUrl(item);
    if(cameraMedia?.stream!==stream || (cameraEmbed.firstChild && cameraEmbed.firstChild.src!==embedUrl))clearCameraPlayer();
    const showStatus=text=>{cameraStatus.textContent=item.source+' · '+text;};
    if(embedUrl){
      if(!cameraEmbed.firstChild){
        const iframe=document.createElement('iframe');
        iframe.title=item.title+' jonli efiri';
        iframe.allow='autoplay; picture-in-picture; fullscreen';
        iframe.allowFullscreen=true;
        iframe.sandbox='allow-scripts allow-same-origin allow-presentation';
        iframe.src=embedUrl;
        cameraEmbed.append(iframe);
      }
      cameraFrame.hidden=true;cameraEmbed.hidden=false;
      showStatus('Jonli efir pleyeri');
    }else if(stream){
      if(!cameraMedia){
        cameraMedia={video:cameraVideo,stream,started:false,paused:false,retryAt:0};
        cameraVideo.setAttribute('aria-label',item.title+' jonli efiri');
        cameraVideo.onplaying=()=>{
          cameraFrame.hidden=true;cameraVideo.hidden=false;showStatus('Jonli efir');
        };
        start(cameraMedia,()=>{
          cameraVideo.hidden=true;cameraFrame.hidden=false;
          showStatus('Efirga ulanib bo‘lmadi · '+cameraLabel(item));
        });
      }
      showStatus(cameraMedia.retryAt ? 'Efirga ulanib bo‘lmadi · '+cameraLabel(item) :
        cameraVideo.hidden ? 'Efirga ulanmoqda…' : 'Jonli efir');
    }else showStatus(cameraLabel(item));
  }
  camera.onchange=showCamera;
  img.onerror=()=>{img.hidden=true;};
  $('#atlas-cameras').onclick=()=>{
    if($('.atlas-panel').classList.contains('expanded'))$('#map-expand').click();
    $('#atlas-camera-shelf').scrollIntoView({block:'start'});
    $('#atlas-camera-title').focus({preventScroll:true});
  };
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
    if(item.kind==='broadcast'){clearCameraPlayer();selectChannel(item);}
    else {clearEmbed();camera.value=item.id;showCamera();}
  });
  window.addEventListener('home-camera-preview', event => {
    slot.hidden = cameraMonitor.hidden = true;
    clearCameraPlayer();
    clearEmbed();
    homeMonitor.hidden = false;
    $('#media-title').textContent = event.detail.name;
    $('#home-camera-image').alt = event.detail.name;
    if (!wall.open) wall.showModal();
  });
  function renderCameras(cameras){
    const shelf=$('#camera-shelf');
    const key=JSON.stringify(cameras.map(item=>[item.id,item.image_url,item.live_url,item.player_url,item.source_live,item.at]));
    if(key===cameraKey)return;
    cameraKey=key;
    const focusId=shelf.contains(document.activeElement) && document.activeElement.dataset.camera;
    shelf.replaceChildren();
    if(!cameras.length){
      const empty=document.createElement('p');empty.className='rail-empty';
      empty.textContent='Ochiq kameralar ro‘yxati yuklanmadi.';shelf.append(empty);
    }
    for(const item of cameras){
      const card=document.createElement('button'), picture=document.createElement('span');
      const title=document.createElement('strong'), caption=document.createElement('small');
      card.type='button';card.className='public-camera-card';card.dataset.camera=item.id;
      picture.className='public-camera-picture';
      if(item.image_url){
        const frame=document.createElement('img');
        frame.loading='lazy';frame.alt='';frame.referrerPolicy='no-referrer';
        frame.onerror=()=>{frame.remove();caption.textContent=item.source+' · Kadr ochilmadi';};
        frame.src=item.image_url;picture.append(frame);
      }
      const mode=document.createElement('span');mode.className='public-camera-mode';
      if(item.live_url || item.player_url){
        mode.innerHTML=icon('play');mode.append('Jonli efir');
      }else mode.textContent=item.source_live?'Efir manbada':item.image_url?'Kadr':'Efir mavjud emas';
      picture.append(mode);
      title.textContent=item.title;caption.textContent=item.source+' · '+cameraLabel(item);
      card.append(picture,title,caption);card.onclick=()=>openMonitor(item);
      shelf.append(card);
      if(focusId===item.id)card.focus({preventScroll:true});
    }
  }
  function paint(result){
    const liveSelection=wall.open && !slot.hidden && selector.value;
    const previousLive=channels.find(ch=>ch.id===liveSelection)?.video_id;
    for(const [id,code] of Object.entries(result.live_videos||{})){
      const index=channels.findIndex(ch=>ch.id===id);
      if(index<0 || (channels[index].video_id||'')===code)continue;
      const {poster, ...channel}=channels[index];
      channels[index]=withPoster({...channel,video_id:code,embedded:false});
    }
    for(const [id,field] of [['house','house_stream'],['assemblee','assemblee_stream']]){
      if(!Object.hasOwn(result,field))continue;
      const index=channels.findIndex(ch=>ch.id===id), m=media[index];
      if(m.stream!==result[field]){
        if(m.started)release(m);
        m.stream=result[field];m.retryAt=0;
        if(liveSelection===id)selectChannel(channels[index]);
      }
    }
    const failed=new Set(result.unavailable||[]);
    const cached=items.filter(row=>failed.has(row.feed) || failed.has('Ommaviy manbalar'));
    items=[...(result.items||[]),...cached];
    videoFeedsLoaded ||= Array.isArray(result.items) && !failed.has('Ommaviy manbalar');
    publishWorldData();
    const updated=channels.find(ch=>ch.id===liveSelection);
    if(updated && updated.video_id!==previousLive)selectChannel(updated);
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
    $('#feed-health').textContent='ADSB.lol · '+routes.length+' kuzatuv';
    const health=$('#atlas-source-health');
    health.textContent=result.unavailable?.length?'Vaqtincha ulanmagan manbalar: '+result.unavailable.join(', '):'';
    health.hidden=!health.textContent;
  }
  let publishedVideos='';
  function publishWorldData(force=true){
    const now=Date.now();
    recentVideos=items.filter(item=>item.recent && videoCode.test(item.video_id||'') &&
      now-Date.parse(item.at)>=0 && now-Date.parse(item.at)<=72*3600000)
      .sort((a,b)=>Date.parse(b.at)-Date.parse(a.at)).map(withPoster);
    const key=recentVideos.map(item=>item.id).join(',');
    if(!force && key===publishedVideos)return;
    publishedVideos=key;
    renderStations();
    window.dispatchEvent(new CustomEvent('world-data',{detail:[...channels,...recentVideos,...items.filter(item=>!item.recent)]}));
  }
  async function tick(){
    if(document.hidden || state.page!=='live' || document.body.classList.contains('floating')){
      return;
    }
    publishWorldData(false);
    if(!window.pywebview?.api || busy || Date.now()<next)return;
    busy=true;
    try {paint(await rpc('hud-observations',{environment:'local'}));}
    catch {paint({items:[],unavailable:['Ommaviy manbalar']});}
    finally {busy=false;next=Date.now()+90000;}
  }
  // The channel catalogue is available while the first observation request is pending.
  setTimeout(publishWorldData,0);
  setInterval(tick,1000);
})();
