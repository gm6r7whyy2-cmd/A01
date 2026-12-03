// Evidence cards identify the news source or speaker. For the summit archive the
// map pins identify the two delegations, while both speeches took place in Washington.
const hudStories=(()=>{
  const archive={
    id:'archive:c5-2025',topic:'C5+1 · Vashington sammiti',type:'Mavzudosh',archive:true,
    reason:'Ikki rasmiy manba 2025-yil 6-noyabrdagi bitta sammit haqida. Nuqtalar delegatsiyalar poytaxtlarini ko‘rsatadi.',
    a:{title:'Donald Tramp · Markaziy Osiyo rahbarlari bilan uchrashuv',source:'Oq uy',place:'Vashington',lat:38.90,lon:-77.04,
       at:'2025-11-06',url:'https://www.whitehouse.gov/videos/president-trump-participates-in-a-dinner-with-central-asian-countries/',
       video_url:'https://www.youtube.com/watch?v=xr8czDU76Fs'},
    b:{title:'Shavkat Mirziyoyev · C5+1 doirasidagi hamkorlik',source:'Prezident matbuot xizmati',place:'Toshkent',lat:41.31,lon:69.28,
       at:'2025-11-06',url:'https://president.uz/oz/lists/view/8635'}
  };
  const response={
    id:'archive:sotu-2024',topic:'AQSH · 2024-yilgi Kongressga murojaat',type:'Javob',archive:true,
    reason:'Senat respublikachilarining 7-martdagi bayonoti Keti Brittning Jo Bayden nutqiga rasmiy javob berganini tasdiqlaydi.',
    a:{title:'Jo Baydenning Kongressga murojaati',source:'C-SPAN',place:'Vashington',lat:38.89,lon:-77.01,
       at:'2024-03-07',url:'https://www.youtube.com/watch?v=7V01QvlQels',video_url:'https://www.youtube.com/watch?v=7V01QvlQels'},
    b:{title:'Senator Keti Brittning javob nutqi',source:'Senat respublikachilari',place:'Montgomeri',lat:32.38,lon:-86.30,
       at:'2024-03-07',url:'https://www.republicanleader.senate.gov/newsroom/press-releases/senator-katie-britt-delivers-republican-response-to-the-nation/',
       video_url:'https://www.pbs.org/newshour/politics/watch-live-alabama-sen-katie-britt-delivers-gop-response-to-the-2024-state-of-the-union'}
  };
  const topics=[
    ['C5+1',/[cс]5\s*\+\s*1/i],['Transafg‘on temir yo‘li',/trans.?afg.{0,20}(?:rail|temir|желез)/i],
    ['Xitoy–Qirg‘iziston–O‘zbekiston temir yo‘li',/(?:xitoy|china).{0,12}(?:qirg|kyrgyz).{0,12}(?:o.zbek|uzbek)/i],
    ['Ukrainada sulh',/^(?=.*(?:ukrain|украин))(?=.*(?:sulh|otashkesim|ceasefire|peace plan|tinchlik rejasi|перемири))/is],
    ['G‘azoda sulh',/^(?=.*(?:g.za|gaza|газ[аеы]))(?=.*(?:sulh|ceasefire|otashkesim|перемири))/is],
    ['NATO va Ukraina',/^(?=.*(?:nato|нато))(?=.*(?:ukrain|украин))/is],
    ['Eron yadro dasturi',/^(?=.*(?:eron|iran|иран))(?=.*(?:yadro|nuclear|ядер))/is],
    ['Orol dengizi',/orol dengiz|aral sea|аральск/i],
    ['Shanxay hamkorlik tashkiloti',/shanxay hamkorlik|shanghai cooperation|шос\b/i],
    ['COP iqlim anjumani',/\bCOP\s*\d{2}\b/i]
  ];
  const textOf=r=>[r.title,r.detail,r.original?.title,r.original?.detail].filter(Boolean).join(' ');
  const canonical=url=>(url||'').split(/[?#]/)[0].replace(/\/$/,'');
  const political=/prezident|president|vazir|minister|parlament|sammit|summit|tramp|trump|mirziyoyev|to.qayev|putin|zelensk|diplomat|sanksiya|hukumat|saylov|koalitsiya|muzokara|nato/i;
  const generic=new Set('prezident president vazir minister parlament sammit summit tramp trump putin mirziyoyev bayonot davlat hukumat bo‘ldi haqida uchun bilan aytdi dedi javob berdi mumkin mamlakat bo‘yicha yangi birinchi qilish ko‘ra ma’lum after about says could during world first today yangi'.split(' '));
  function keywords(title){
    return new Set((title.toLowerCase().replace(/[’ʼʻ']/g,'‘').match(/[a-zа-яёқғҳў‘]{4,}/gu)||[])
      .map(token=>token.replace(/(?:larining|larida|larning|larini|ning|dagi|dan|larda|larni|lar|ga|ni|da)$/,''))
      .filter(word=>word.length>=4 && !generic.has(word)));
  }
  function collect(items){
    const pool=items.filter(r=>['news','caption'].includes(r.kind) && Number.isFinite(r.lat) && Number.isFinite(r.lon));
    const rows=pool.map(r=>({r,tags:topics.filter(([,rx])=>rx.test(textOf(r))).map(([tag])=>tag)}));
    const words=pool.map(r=>keywords(r.title)),frequency=new Map();
    for(const set of words)for(const word of set)frequency.set(word,(frequency.get(word)||0)+1);
    const pairs=[],used=new Set();
    for(let i=0;i<rows.length;i++)for(let j=i+1;j<rows.length;j++){
      let [a,b]=[rows[i].r,rows[j].r].sort((a,b)=>Date.parse(a.at)-Date.parse(b.at));
      if(!Number.isFinite(Date.parse(a.at)) || !Number.isFinite(Date.parse(b.at)) || Date.parse(b.at)-Date.parse(a.at)>3*86400000)continue;
      const citation=b.reply_refs?.find(ref=>a.url && ref.url===canonical(a.url));
      let topic=rows[i].tags.find(tag=>rows[j].tags.includes(tag));
      let shared=[];
      if(!topic && political.test(textOf(a)) && political.test(textOf(b))){
        shared=[...words[i]].filter(w=>words[j].has(w) && frequency.get(w)<=Math.max(3,pool.length*.12));
        if(shared.length>=2)topic=shared.slice(0,3).join(' · ');
      }
      if(!citation && (!topic || a.source===b.source))continue;
      if(canonical(a.url) && canonical(a.url)===canonical(b.url))continue;
      const signature=[topic||'javob',a.source,b.source].sort().join('|');
      if(!citation && used.has(signature))continue;
      used.add(signature);
      pairs.push({a,b,id:a.id+'|'+b.id,topic:topic||'Siyosiy bayonot',type:citation?'Javob':'Mavzudosh',
        reason:citation?citation.evidence:(shared.length?'Sarlavhalarda mos kelgan so‘zlar: '+shared.join(', ')+'. ':'Ikki manbada bir mavzu tilga olingan. ')+[a.place,b.place].filter(Boolean).join(' · ')});
    }
    pairs.sort((a,b)=>Number(b.type==='Javob')-Number(a.type==='Javob') ||
      Number(b.a.kind==='caption'||b.b.kind==='caption')-Number(a.a.kind==='caption'||a.b.kind==='caption') ||
      Date.parse(b.b.at)-Date.parse(a.b.at));
    return [...pairs.slice(0,9),archive,response];
  }
  return {collect};
})();
