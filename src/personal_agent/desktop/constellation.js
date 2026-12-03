function constellationMarkup() {
  return '<section id="constellation" class="panel"><header class="panel-head"><div><h2>Hindsight Constellation</h2>' +
    '<p id="constellation-status" role="status">Hindsight grafigi yuklanmoqda…</p></div></header>' +
    '<div class="constellation-controls"><form><select name="view" aria-label="Graf turi"><option value="memories">Xotira bog‘lanishlari</option>' +
    '<option value="entities">Birga uchragan obyektlar</option></select><input name="query" type="search" maxlength="160" aria-label="Grafdan qidirish" placeholder="Grafdan qidirish">' +
    '<button class="button" type="submit">Yangilash</button></form><button class="button" data-os="hindsight" type="button">Hindsight indeksini yangilash</button></div>' +
    '<div class="constellation-layout"><div class="constellation-board"><canvas aria-label="Xotira yulduz turkumi"></canvas>' +
    '<div class="constellation-zoom"><button class="button" data-graph-zoom="in" aria-label="Yaqinlashtirish">+</button>' +
    '<button class="button" data-graph-zoom="out" aria-label="Uzoqlashtirish">−</button><button class="button" data-graph-zoom="reset">Markazga</button></div></div>' +
    '<aside><label>Tugunni tanlang<select id="constellation-node"></select></label><div id="constellation-detail"></div>' +
    '<ul class="constellation-legend"><li style="--link:#619cff">Semantik</li><li style="--link:#4dcbca">Vaqt</li>' +
    '<li style="--link:#e6b578">Obyekt</li><li style="--link:#b091f2">Sabab</li><li style="--link:#a5aebf">Birga uchrash</li></ul></aside></div></section>';
}

const graphColors = {semantic:'#619cff', temporal:'#4dcbca', entity:'#e6b578',
  causal:'#b091f2', cooccurrence:'#a5aebf'};

function connectConstellation() {
  const host = $('#constellation');
  if (!host || host.dataset.ready) return;
  host.dataset.ready = 'true';
  const canvas = host.querySelector('canvas');
  const pen = canvas.getContext('2d');
  const status = host.querySelector('[role=status]');
  const select = $('#constellation-node');
  const detail = $('#constellation-detail');
  const form = host.querySelector('form');
  let nodes = [], edges = [], active, hovered, start, request = 0;
  let zoom = 1, panX = 0, panY = 0;

  function draw() {
    const w = canvas.clientWidth, h = canvas.clientHeight;
    if (!w || !h) return;
    const px = Math.min(2,devicePixelRatio || 1);
    canvas.width = w*px; canvas.height = h*px;
    pen.setTransform(px,0,0,px,0,0);
    const point = row => [w/2 + panX + row.x*w*zoom, h/2 + panY + row.y*h*zoom];
    const focused = active || hovered;
    for (const {a,b,color} of edges) {
      pen.beginPath(); pen.moveTo(...point(a)); pen.lineTo(...point(b));
      pen.strokeStyle = color;
      pen.lineWidth = focused === a || focused === b ? 1.8 : .75;
      pen.globalAlpha = focused ? (focused === a || focused === b ? .92 : .18) : .48;
      pen.stroke();
    }
    for (const row of nodes) {
      const [x,y] = point(row);
      row.hit = {x,y};
      const radius = 3 + Math.min(7, Math.sqrt(row.degree));
      pen.globalAlpha = focused === row ? 1 : Math.min(.92,.4 + row.degree*.08);
      pen.beginPath(); pen.arc(x,y,radius,0,Math.PI*2);
      pen.fillStyle = focused === row ? '#f4f7ff' : '#9ecbfc'; pen.fill();
      if (focused === row || (zoom > 1.5 && row.degree > 3)) {
        pen.font = '12px Geist, system-ui';
        pen.fillStyle = '#edf3ff';
        pen.fillText(row.label.slice(0,55), x+11,y+4);
      }
    }
    pen.globalAlpha = 1;
  }

  function show(row) {
    active = row;
    select.value = row?.id || '';
    detail.replaceChildren();
    if (row) {
      const title = document.createElement('h3');
      title.textContent = row.label;
      const text = document.createElement('p');
      text.textContent = row.text || row.context || '';
      const meta = document.createElement('small');
      meta.textContent = [row.date, row.entities, row.degree + ' ta bog‘lanish'].filter(Boolean).join(' · ');
      detail.append(title, text, meta);
    }
    draw();
  }
  function arrange(data) {
    nodes = data.nodes.map(row => row.data).filter(row => row?.id).sort((a,b)=>String(a.id).localeCompare(String(b.id)))
      .map((row,i,list) => {
        const radius = .41*Math.sqrt((i+.5)/list.length), angle=i*2.399963;
        return {...row, id:String(row.id), label:row.label || row.text || String(row.id),
                x:radius*Math.cos(angle), y:radius*Math.sin(angle), degree:0};
      });
    const byId = new Map(nodes.map(row => [row.id,row]));
    edges = data.edges.map(row => row.data).filter(Boolean).flatMap(row => {
      const a = byId.get(String(row.source)), b = byId.get(String(row.target));
      if (!a || !b || a === b) return [];
      a.degree++; b.degree++;
      return [{a,b,color:graphColors[row.linkType] || graphColors.cooccurrence}];
    });
    for (let pass=0; pass<42; pass++) {
      for (const {a,b} of edges) {
        const dx=(a.x-b.x)*.019, dy=(a.y-b.y)*.019;
        a.x-=dx; a.y-=dy; b.x+=dx; b.y+=dy;
      }
      for (let i=0; i<nodes.length; i++) for (let j=i+1; j<nodes.length; j++) {
        const a=nodes[i], b=nodes[j], dx=a.x-b.x, dy=a.y-b.y, square=dx*dx+dy*dy || .00001;
        if (square>.013) continue;
        const shift=Math.min(.085,.00014/square);
        a.x+=dx*shift; a.y+=dy*shift; b.x-=dx*shift; b.y-=dy*shift;
      }
    }
    select.replaceChildren(new Option('Tugunni tanlang',''), ...nodes.map(row=>new Option(row.label.slice(0,100),row.id)));
    zoom=1; panX=panY=0; hovered=null; show(null);
  }
  async function load() {
    const serial = ++request;
    status.textContent = 'Hindsight grafigi yuklanmoqda…';
    try {
      const data = await rpc('memory-constellation', Object.fromEntries(new FormData(form)));
      if (!host.isConnected || serial !== request) return;
      arrange(data);
      status.textContent = nodes.length ? nodes.length + ' ta tugun · ' + edges.length + ' ta bog‘lanish'
        : data.unavailable ? 'Hindsight xizmatiga ulanib bo‘lmadi.' : 'Hindsight bankida mos tugun topilmadi.';
    } catch (error) { if (serial === request) status.textContent = error.message; }
  }
  function hit(event) {
    return nodes.find(row => row.hit && Math.hypot(row.hit.x-event.offsetX,row.hit.y-event.offsetY)<11);
  }
  canvas.onpointerdown = event => {
    start = {x:event.clientX,y:event.clientY,panX,panY,row:hit(event)};
    canvas.setPointerCapture(event.pointerId);
  };
  canvas.onpointermove = event => {
    if (start) {
      panX=start.panX+event.clientX-start.x; panY=start.panY+event.clientY-start.y; draw();
    } else if (hit(event) !== hovered) {
      hovered = hit(event); draw();
    }
  };
  canvas.onpointerup = event => {
    if (start && Math.hypot(event.clientX-start.x,event.clientY-start.y)<5) show(start.row);
    start=null;
  };
  canvas.onlostpointercapture = () => { start=null; };
  canvas.onpointerleave = () => { hovered=null; draw(); };
  canvas.addEventListener('wheel', event => {
    event.preventDefault();
    zoom=Math.max(.55,Math.min(6,zoom*(event.deltaY<0?1.17:1/1.17))); draw();
  }, {passive:false});
  host.querySelectorAll('[data-graph-zoom]').forEach(button => button.onclick = () => {
    if (button.dataset.graphZoom === 'reset') { zoom=1; panX=panY=0; }
    else zoom=Math.max(.55,Math.min(6,zoom*(button.dataset.graphZoom==='in'?1.3:1/1.3)));
    draw();
  });
  select.onchange=()=>show(nodes.find(row=>row.id===select.value));
  form.onsubmit=event=>{event.preventDefault();load();};
  form.elements.view.onchange=()=>{
    form.elements.query.disabled=form.elements.view.value==='entities';
    load();
  };
  new ResizeObserver(draw).observe(canvas);
  load();
}
