const constellationTypes = {
  semantic: {label:'Semantik', color:'#79a9ff'},
  temporal: {label:'Vaqt', color:'#50d6c8'},
  entity: {label:'Obyekt', color:'#efbe82'},
  causal: {label:'Sabab', color:'#c5a0ff'},
  cooccurrence: {label:'Birga uchrash', color:'#b3bfd5'},
};

function constellationMarkup() {
  const filters = Object.entries(constellationTypes).map(([type, {label, color}]) =>
    `<button type="button" class="constellation-filter" data-link-type="${type}" aria-pressed="true"
      style="--link:${color}"><i></i>${label}<span></span></button>`).join('');
  return `<section id="constellation" class="panel" aria-labelledby="constellation-title">
    <header class="panel-head"><div>
      <h2 id="constellation-title">Hindsight xotira grafigi</h2>
      <p id="constellation-status" role="status">Graf yuklanmoqda…</p>
    </div></header>
    <div class="constellation-controls">
      <form>
        <select name="view" aria-label="Graf turi">
          <option value="memories">Xotira bog‘lanishlari</option>
          <option value="entities">Birga uchragan obyektlar</option>
        </select>
        <input name="query" type="search" maxlength="160" aria-label="Grafdan qidirish" placeholder="Grafdan qidirish">
        <button class="button" type="submit">Yangilash</button>
      </form>
      <button class="button subtle" data-os="hindsight" type="button">Hindsight indeksini yangilash</button>
    </div>
    <div class="constellation-filters" role="group" aria-label="Bog‘lanish turi bo‘yicha filtr">
      <span>Bog‘lanish turlari</span>${filters}
    </div>
    <div class="constellation-layout">
      <div class="constellation-board">
        <div class="constellation-viewport" data-empty>
          <canvas tabindex="0" aria-label="Xotira bog‘lanishlari grafigi" aria-describedby="constellation-help"></canvas>
          <p class="constellation-empty">Graf yuklanmoqda…</p>
        </div>
        <div class="constellation-footer">
          <div class="constellation-zoom" role="group" aria-label="Graf masshtabi">
            <button class="button" type="button" data-graph-zoom="out" aria-label="Uzoqlashtirish">−</button>
            <span class="constellation-scale">100%</span>
            <button class="button" type="button" data-graph-zoom="in" aria-label="Yaqinlashtirish">+</button>
            <button class="button subtle" type="button" data-graph-zoom="reset">Sig‘dirish</button>
          </div>
          <div class="constellation-view-actions">
            <button class="button subtle" type="button" data-graph-orbit aria-pressed="false">Avto aylantirish</button>
            <button class="button subtle" type="button" data-graph-expand aria-pressed="false">Katta ko‘rinish</button>
          </div>
          <p id="constellation-help">Aylantirish uchun fonni suring yoki strelkalardan foydalaning. Shift bilan grafni siljiting. Tafsilot uchun tugunni tanlang.</p>
        </div>
      </div>
      <aside class="constellation-inspector">
        <label for="constellation-node">Tugun tafsilotlari</label>
        <select id="constellation-node" disabled><option value="">Tugunni tanlang</option></select>
        <div id="constellation-detail"></div>
      </aside>
    </div>
  </section>`;
}

// Bundle parallel links for drawing while retaining every relationship in the inspector.
function constellationGraph(data) {
  const nodes = [];
  const byId = new Map();
  for (const {data: row} of data.nodes) {
    if (row?.id == null || row.id === '') continue;
    const id = String(row.id);
    if (byId.has(id)) continue;
    const node = {...row, id, label: String(row.label || row.text || id), degree:0, links:[]};
    byId.set(id, node);
    nodes.push(node);
  }
  const pairs = new Map();
  const counts = Object.fromEntries(Object.keys(constellationTypes).map(type => [type, 0]));
  for (const {data: row} of data.edges) {
    const a = byId.get(String(row?.source));
    const b = byId.get(String(row?.target));
    if (!a || !b || a === b) continue;
    const type = Object.hasOwn(constellationTypes, row.linkType) ? row.linkType : 'cooccurrence';
    const weight = Math.max(0, Number(row.weight) || 0);
    const key = JSON.stringify([a.id, b.id].sort());
    if (!pairs.has(key)) {
      const pair = {a, b, links:[], weight:0};
      pairs.set(key, pair);
      a.links.push(pair);
      b.links.push(pair);
    }
    const pair = pairs.get(key);
    pair.links.push({type, weight, entity:row.entityName});
    pair.weight = Math.max(pair.weight, weight);
    counts[type]++;
    a.degree++;
    b.degree++;
  }
  for (const pair of pairs.values()) pair.links.sort((a,b) => b.weight - a.weight);
  return {nodes, pairs:[...pairs.values()], counts};
}

function positionConstellation(nodes) {
  const spacing = 76;
  const radius = spacing * Math.sqrt(nodes.length) * .55;
  nodes.forEach((node, index) => {
    const distance = nodes.length === 1 ? 0 : radius * Math.sqrt((index + .5) / nodes.length);
    const angle = index * 2.399963;
    const x = Math.cos(angle), y = Math.sin(angle);
    const spread = distance / (x**4 + y**4)**.25;
    node.x = spread * x;
    node.y = spread * y;
    node.originX = node.x;
    node.originY = node.y;
    node.z = nodes.length > 2 ? Math.sin(index * 2.713) * .42 : 0;
    node.radius = 4 + Math.min(5, Math.sqrt(node.links.length) * .72);
  });

  // A dense graph needs a spacing floor and a bounded number of springs per node.
  const links = new Set(nodes.flatMap(node => [...node.links].sort((a,b) => b.weight - a.weight).slice(0, 3)));
  for (let pass = 0; pass < 48; pass++) {
    const cooling = 1 - pass / 56;
    for (const {a, b} of links) {
      const dx = b.x - a.x, dy = b.y - a.y;
      const distance = Math.hypot(dx, dy);
      if (distance <= spacing) continue;
      const shift = (distance - spacing) / distance * .014 * cooling;
      a.x += dx * shift;
      a.y += dy * shift;
      b.x -= dx * shift;
      b.y -= dy * shift;
    }
    for (let i = 0; i < nodes.length; i++) {
      const a = nodes[i];
      a.x += (a.originX - a.x) * .09 * cooling;
      a.y += (a.originY - a.y) * .09 * cooling;
      for (let j = i + 1; j < nodes.length; j++) {
        const b = nodes[j];
        const dx = b.x - a.x || .01, dy = b.y - a.y;
        const distance = Math.hypot(dx, dy);
        if (distance >= spacing) continue;
        const shift = (spacing - distance) / distance * .29 * cooling;
        a.x -= dx * shift;
        a.y -= dy * shift;
        b.x += dx * shift;
        b.y += dy * shift;
      }
    }
  }
  if (!nodes.length) return;
  const left = Math.min(...nodes.map(node => node.x)), right = Math.max(...nodes.map(node => node.x));
  const top = Math.min(...nodes.map(node => node.y)), bottom = Math.max(...nodes.map(node => node.y));
  const spanX = Math.max(spacing * 1.6, right - left);
  const spanY = Math.max(spacing * 1.6, bottom - top);
  for (const node of nodes) {
    node.x = (node.x - (left + right) / 2) / spanX;
    node.y = (node.y - (top + bottom) / 2) / spanY;
  }
}

function connectConstellation() {
  const slot = $('#constellation-slot');
  if (slot.firstElementChild) return;
  slot.innerHTML = constellationMarkup();
  const host = slot.firstElementChild;
  const canvas = host.querySelector('canvas');
  const pen = canvas.getContext('2d');
  const viewport = canvas.parentElement;
  const empty = viewport.querySelector('p');
  const status = host.querySelector('[role=status]');
  const select = host.querySelector('#constellation-node');
  const detail = host.querySelector('#constellation-detail');
  const form = host.querySelector('form');
  const query = form.elements.query;
  const filters = [...host.querySelectorAll('[data-link-type]')];
  const zoomButtons = [...host.querySelectorAll('[data-graph-zoom]')];
  const orbitButton = host.querySelector('[data-graph-orbit]');
  const expandButton = host.querySelector('[data-graph-expand]');
  const scaleLabel = host.querySelector('.constellation-scale');
  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const enabledTypes = new Set(Object.keys(constellationTypes));
  let nodes = [], ranked = [], pairs = [], counts = {}, visible = [], overview = new Set(), matchedCount = 0;
  let active, hovered, drag, loadedView;
  let request = 0, frame = 0, width = 0, height = 0;
  const defaultView = {x:0, y:0, scale:1, yaw:.13, pitch:-.13};
  let fit = {...defaultView};
  let camera = {...fit}, target = {...fit};
  let inView = false, orbit = false, previousFrame = 0;

  function focusLinks(node) {
    const ranks = new Map();
    for (const link of visible) {
      if (link.a !== node && link.b !== node) continue;
      const other = link.a === node ? link.b : link.a;
      ranks.set(other, link);
    }
    return ranks;
  }

  function refreshLinks() {
    const ranks = new Map();
    visible = [];
    overview = new Set();
    matchedCount = 0;
    for (const pair of pairs) {
      const links = pair.links.filter(link => enabledTypes.has(link.type));
      if (!links.length) continue;
      const link = {...pair, links, weight:links[0].weight, type:links[0].type};
      visible.push(link);
      matchedCount += links.length;
      for (const node of [link.a, link.b]) {
        if (!ranks.has(node)) ranks.set(node, []);
        ranks.get(node).push(link);
      }
    }
    for (const links of ranks.values()) {
      links.sort((a,b) => b.weight - a.weight);
      links.slice(0, nodes.length > 90 ? 1 : 2).forEach(link => overview.add(link));
    }
    updateStatus();
    inspect();
    render();
  }

  function updateStatus() {
    for (const button of filters) {
      const type = button.dataset.linkType;
      button.lastElementChild.textContent = counts[type] || 0;
      button.disabled = !counts[type];
      button.setAttribute('aria-pressed', enabledTypes.has(type));
    }
    if (!nodes.length) return;
    const total = Object.values(counts).reduce((sum, count) => sum + count, 0);
    const connections = matchedCount === total ? `${total} ta bog‘lanish` : `${total} ta bog‘lanishdan ${matchedCount} tasi filtrga mos`;
    status.textContent = `${nodes.length} ta tugun · ${connections}`;
  }

  function projection(view) {
    return {cy:Math.cos(view.yaw), sy:Math.sin(view.yaw), cp:Math.cos(view.pitch), sp:Math.sin(view.pitch),
      sizeX:Math.max(64,width - 48), sizeY:Math.max(64,height - 48), sizeZ:Math.min(width,height) * .83,
      focal:Math.max(width,height) * 1.45};
  }

  function projectNode(node, p) {
    const x = node.x * p.sizeX, y = node.y * p.sizeY, z = node.z * p.sizeZ;
    const rotatedX = x * p.cy + z * p.sy;
    const depthY = z * p.cy - x * p.sy;
    const depth = y * p.sp + depthY * p.cp;
    const perspective = p.focal / Math.max(p.focal * .42, p.focal - depth);
    return {x:rotatedX * perspective, y:(y*p.cp - depthY*p.sp) * perspective, depth, perspective};
  }

  function point(node, p = projection(camera)) {
    const projected = projectNode(node, p);
    const density = nodes.length > 84 ? Math.max(.64, 1 - (nodes.length - 84) / 460) : 1;
    return {x:(projected.x - camera.x) * camera.scale + width/2,
      y:(projected.y - camera.y) * camera.scale + height/2, depth:projected.depth,
      radius:Math.max(2.4, node.radius * projected.perspective * density)};
  }

  function render() {
    if (!frame) frame = requestAnimationFrame(draw);
  }

  function draw(now) {
    frame = 0;
    if (!width || !height || slot.hidden || document.hidden) return;
    const orbiting = orbit && inView && !reducedMotion.matches && !drag && !hovered && !active;
    const elapsed = previousFrame ? Math.min(34, now - previousFrame) : 0;
    previousFrame = now;
    if (orbiting) target.yaw += elapsed * .00023;
    const animate = !reducedMotion.matches &&
      (Math.abs(target.scale - camera.scale) > .002 ||
       Math.hypot(target.x - camera.x, target.y - camera.y) * target.scale > .35 ||
       Math.hypot(target.yaw - camera.yaw, target.pitch - camera.pitch) > .001);
    if (animate) {
      for (const key of ['x', 'y', 'scale', 'yaw', 'pitch']) camera[key] += (target[key] - camera[key]) * .23;
    } else {
      camera = {...target};
    }
    if (animate || orbiting) render();
    const ratio = Math.min(2, devicePixelRatio || 1);
    const backingWidth = Math.round(width * ratio), backingHeight = Math.round(height * ratio);
    if (canvas.width !== backingWidth || canvas.height !== backingHeight) {
      canvas.width = backingWidth;
      canvas.height = backingHeight;
    }
    pen.setTransform(ratio, 0, 0, ratio, 0, 0);
    pen.clearRect(0, 0, width, height);
    const focus = hovered || active;
    const neighbors = focusLinks(focus);
    const highlights = new Set(neighbors.values());
    const p = projection(camera);
    const screen = new Map(nodes.map(node => [node, point(node,p)]));
    const points = [...screen];

    function drawLink(link, emphasized) {
      const a = screen.get(link.a), b = screen.get(link.b);
      pen.beginPath();
      pen.moveTo(a.x, a.y);
      pen.lineTo(b.x, b.y);
      pen.strokeStyle = constellationTypes[link.type].color;
      pen.lineWidth = emphasized ? 1.5 : 1;
      pen.globalAlpha = emphasized ? .76 : focus ? .12 : .33;
      pen.stroke();
    }
    for (const link of overview) if (!highlights.has(link)) drawLink(link, false);
    for (const link of highlights) drawLink(link, true);

    for (const [node, {x, y, radius, depth}] of points.sort((a,b) => a[1].depth - b[1].depth)) {
      const selected = node === active;
      const highlighted = node === focus;
      const neighbor = neighbors.get(node);
      const visibility = Math.min(1, Math.max(.46, .83 + depth / p.focal));
      pen.globalAlpha = focus && !highlighted && !selected && !neighbor ? .27 : highlighted || neighbor ? 1 : visibility;
      if (highlighted || selected) {
        pen.beginPath();
        pen.arc(x,y,radius + 7,0,Math.PI * 2);
        pen.fillStyle = '#8cddff2a';
        pen.fill();
        pen.strokeStyle = '#a4e8ff';
        pen.lineWidth = 1.2;
        pen.stroke();
      }
      pen.beginPath();
      pen.arc(x,y,radius,0,Math.PI * 2);
      pen.fillStyle = highlighted || selected ? '#e9faff'
        : neighbor ? constellationTypes[neighbor.type].color : node.degree ? '#8cceff' : '#8e9fb7';
      pen.fill();
      pen.strokeStyle = '#0b1329';
      pen.lineWidth = 1.3;
      pen.stroke();
    }

    const labels = [];
    const contextual = focus ? [...neighbors.keys()] : ranked;
    const candidates = [...new Set([focus, active, ...contextual])].filter(Boolean);
    const limit = camera.scale / fit.scale > 1.5 ? 24 : Math.max(4, Math.min(12, Math.floor(width / 95)));
    pen.font = '12px Geist, system-ui, sans-serif';
    pen.textBaseline = 'middle';
    for (const node of candidates) {
      if (labels.length >= limit) break;
      const {x,y,radius} = screen.get(node);
      if (x < 0 || x > width || y < 0 || y > height) continue;
      const maxWidth = Math.min(168, width * .42);
      const label = node.label.replace(/\s+/g, ' ').trim();
      let text = label.slice(0, 45);
      while (text && pen.measureText(text + (text === label ? '' : '…')).width > maxWidth) text = text.slice(0, -1);
      if (text !== label) text += '…';
      const w = pen.measureText(text).width + 12, h = 23, offset = radius + 5;
      const locations = [
        {x:x+offset, y:y-h/2}, {x:x-offset-w, y:y-h/2},
        {x:x-w/2, y:y+offset}, {x:x-w/2, y:y-offset-h},
      ];
      const free = ({x, y}) => points.every(([other, p]) =>
        other === node || p.x < x-p.radius || p.x > x+w+p.radius ||
        p.y < y-p.radius || p.y > y+h+p.radius);
      const inside = p => p.x >= 4 && p.y >= 4 && p.x+w <= width-4 && p.y+h <= height-4;
      const clear = p => labels.every(box => p.x+w+4 < box.x || p.x > box.x+box.w+4 ||
        p.y+h+4 < box.y || p.y > box.y+box.h+4);
      const place = locations.find(p => inside(p) && clear(p) && free(p))
        || (node === focus ? locations.find(inside) : null);
      if (!place) continue;
      labels.push({...place, w, h});
      pen.globalAlpha = 1;
      pen.beginPath();
      pen.roundRect(place.x,place.y,w,h,5);
      pen.fillStyle = node === focus ? '#1e3a54' : '#101c34';
      pen.fill();
      pen.fillStyle = node === focus ? '#f2f9ff' : '#c5d5ec';
      pen.fillText(text, place.x+6, place.y+h/2);
    }
    pen.globalAlpha = 1;
  }

  function inspect() {
    select.value = active?.id || '';
    detail.replaceChildren();
    if (!active) {
      const hint = document.createElement('p');
      hint.className = 'constellation-note';
      hint.textContent = nodes.length ? 'Mazmuni va aloqalarini ko‘rish uchun tugunni tanlang.' : 'Graf yuklanganda tugunlar shu yerda ko‘rinadi.';
      detail.append(hint);
      return;
    }
    const title = document.createElement('h3');
    title.textContent = active.label;
    const body = document.createElement('p');
    body.className = 'constellation-node-text';
    body.textContent = [active.text !== active.label && active.text,
      active.context !== 'N/A' && active.context !== active.text && active.context].filter(Boolean).join('\n\n');
    const meta = document.createElement('small');
    const date = active.date && Number.isFinite(Date.parse(active.date)) ?
      formatDate(active.date, {day:'numeric', month:'short', year:'numeric'}) : active.date;
    meta.textContent = [date, active.entities !== 'None' && active.entities].filter(Boolean).join(' · ');
    detail.append(title);
    if (meta.textContent) detail.append(meta);
    if (body.textContent) detail.append(body);

    const related = [...focusLinks(active)].sort((a,b) => b[1].weight - a[1].weight);
    const heading = document.createElement('h4');
    heading.textContent = related.length ? `Bog‘langan tugunlar (${related.length})` : 'Filtrga mos bog‘lanish yo‘q';
    detail.append(heading);
    if (!related.length) return;
    const list = document.createElement('ul');
    list.className = 'constellation-related';
    for (const [node, {links}] of related) {
      const row = document.createElement('li');
      const button = document.createElement('button');
      const name = document.createElement('span');
      const info = document.createElement('small');
      button.type = 'button';
      button.style.setProperty('--link', constellationTypes[links[0].type].color);
      name.textContent = node.label;
      info.textContent = [...new Set(links.map(link => [constellationTypes[link.type].label, link.entity].filter(Boolean).join(' · ')))].join(', ');
      button.append(name, info);
      button.onclick = () => {
        choose(node, true);
        select.focus({preventScroll:true});
      };
      row.append(button);
      list.append(row);
    }
    detail.append(list);
  }

  function choose(node, center = false) {
    active = node;
    hovered = undefined;
    inspect();
    if (node && center) {
      const {x,y} = projectNode(node, projection(target));
      setCamera({...target,x,y});
    } else render();
  }

  function setCamera(next, immediate = false) {
    target = next;
    if (immediate || reducedMotion.matches) camera = {...next};
    const ratio = target.scale / fit.scale;
    scaleLabel.textContent = Math.round(ratio * 100) + '%';
    zoomButtons[0].disabled = !nodes.length || ratio <= .551;
    zoomButtons[1].disabled = !nodes.length || ratio >= 5.999;
    zoomButtons[2].disabled = !nodes.length;
    render();
  }

  function measureFit() {
    if (!width || !height || nodes.length < 2) return {...defaultView};
    const p = projection(defaultView);
    const points = nodes.map(node => projectNode(node,p));
    const left = Math.min(...points.map(point => point.x)), right = Math.max(...points.map(point => point.x));
    const top = Math.min(...points.map(point => point.y)), bottom = Math.max(...points.map(point => point.y));
    return {...defaultView, x:(left+right)/2, y:(top+bottom)/2,
      scale: Math.min((width - Math.min(42,width*.2)) / Math.max(44,right-left),
                      (height - Math.min(42,height*.2)) / Math.max(44,bottom-top), 1.1)};
  }

  function reset(animate = true) {
    fit = measureFit();
    setCamera({...fit}, !animate);
  }

  function resize() {
    const nextWidth = canvas.clientWidth, nextHeight = canvas.clientHeight;
    if (!nextWidth || !nextHeight) return;
    const fitted = target.x === fit.x && target.y === fit.y && target.scale === fit.scale
      && target.yaw === fit.yaw && target.pitch === fit.pitch;
    const ratio = target.scale / fit.scale;
    const x = width ? target.x * nextWidth / width : target.x;
    const y = height ? target.y * nextHeight / height : target.y;
    width = nextWidth;
    height = nextHeight;
    fit = measureFit();
    setCamera(fitted ? {...fit} : {...target, x, y, scale:fit.scale * ratio}, true);
  }

  function zoom(factor, x = width / 2, y = height / 2) {
    if (!nodes.length) return;
    const base = x === width / 2 && y === height / 2 ? target : camera;
    const scale = Math.max(fit.scale*.55, Math.min(fit.scale*6, base.scale * factor));
    const move = 1 / base.scale - 1 / scale;
    setCamera({...base, scale, x:base.x+(x-width/2)*move, y:base.y+(y-height/2)*move}, base === camera);
  }

  async function load() {
    const serial = ++request;
    host.setAttribute('aria-busy', 'true');
    status.textContent = 'Graf yuklanmoqda…';
    if (!nodes.length) empty.textContent = status.textContent;
    const params = Object.fromEntries(new FormData(form));
    try {
      const data = await rpc('memory-constellation', params);
      if (serial !== request) return;
      const previous = active?.id;
      ({nodes, pairs, counts} = constellationGraph(data));
      positionConstellation(nodes);
      ranked = [...nodes].sort((a,b) => b.links.length - a.links.length);
      if (loadedView !== params.view) {
        enabledTypes.clear();
        Object.keys(constellationTypes).forEach(type => enabledTypes.add(type));
      }
      loadedView = params.view;
      active = nodes.find(node => node.id === previous);
      hovered = undefined;
      select.replaceChildren(new Option('Tugunni tanlang', ''), ...nodes.map(node =>
        new Option(node.label.slice(0, 100), node.id)));
      select.disabled = !nodes.length;
      viewport.toggleAttribute('data-empty', !nodes.length);
      refreshLinks();
      reset();
      if (!nodes.length) {
        const messages = {
          off:'Xotira grafigini ochish uchun Hindsight indeksini ishga tushiring.',
          empty:params.query ? 'Qidiruvga mos tugun topilmadi.' : 'Hindsight bankida hozircha tugun yo‘q.',
        };
        empty.textContent = data.unavailable ? 'Hindsight xizmatiga ulanib bo‘lmadi. Qayta urinib ko‘ring.'
          : messages[data.phase] || messages.empty;
        status.textContent = empty.textContent;
      }
    } catch (error) {
      if (serial !== request) return;
      if (loadedView) {
        form.elements.view.value = loadedView;
        query.disabled = loadedView === 'entities';
      }
      status.textContent = error.message;
      if (!nodes.length) empty.textContent = error.message;
    } finally {
      if (serial === request) host.removeAttribute('aria-busy');
    }
  }

  function hit(x, y) {
    let closest, distance = Infinity;
    const projectionMatrix = projection(camera);
    for (const node of nodes) {
      const p = point(node, projectionMatrix);
      const next = Math.hypot(p.x-x, p.y-y);
      if (next <= p.radius + 5 && next < distance) {
        closest = node;
        distance = next;
      }
    }
    return closest;
  }

  canvas.onpointerdown = event => {
    if (drag || !nodes.length || event.button !== 0) return;
    const node = event.shiftKey ? undefined : hit(event.offsetX, event.offsetY);
    drag = {id:event.pointerId, x:event.clientX, y:event.clientY, node, camera:{...camera},
      original:node && {x:node.x,y:node.y,z:node.z}, pan:event.shiftKey, moved:false};
    setCamera(camera, true);
    canvas.focus({preventScroll:true});
    canvas.setPointerCapture(event.pointerId);
  };
  canvas.onpointermove = event => {
    if (drag) {
      if (drag.id !== event.pointerId) return;
      const dx = event.clientX - drag.x, dy = event.clientY - drag.y;
      if (!drag.moved && Math.hypot(dx,dy) < 4) return;
      drag.moved = true;
      if (drag.node) {
        const p = projection(drag.camera);
        const scale = drag.camera.scale * projectNode(drag.original,p).perspective;
        const horizontal = dx / scale, vertical = dy / scale;
        drag.node.x = drag.original.x + (p.cy*horizontal + p.sy*p.sp*vertical) / p.sizeX;
        drag.node.y = drag.original.y + p.cp*vertical / p.sizeY;
        drag.node.z = drag.original.z + (p.sy*horizontal - p.cy*p.sp*vertical) / p.sizeZ;
        hovered = drag.node;
        render();
      } else if (drag.pan) {
        hovered = undefined;
        setCamera({...drag.camera, x:drag.camera.x-dx/camera.scale, y:drag.camera.y-dy/camera.scale}, true);
      } else {
        hovered = undefined;
        setCamera({...drag.camera, yaw:drag.camera.yaw+dx*.009,
          pitch:Math.max(-1.25,Math.min(1.25,drag.camera.pitch-dy*.009))}, true);
      }
      return;
    }
    const node = event.pointerType === 'touch' ? undefined : hit(event.offsetX, event.offsetY);
    if (node === hovered) return;
    hovered = node;
    canvas.classList.toggle('has-node', Boolean(node));
    render();
  };
  canvas.onpointerup = event => {
    if (drag?.id !== event.pointerId) return;
    if (!drag.moved) choose(drag.node);
    drag = undefined;
    render();
  };
  canvas.onlostpointercapture = () => { drag = undefined; };
  canvas.onpointerleave = () => {
    hovered = undefined;
    canvas.classList.remove('has-node');
    render();
  };
  canvas.addEventListener('wheel', event => {
    if (!nodes.length || !event.deltaY) return;
    event.preventDefault();
    zoom(event.deltaY < 0 ? 1.15 : 1/1.15, event.offsetX, event.offsetY);
  }, {passive:false});
  canvas.onkeydown = event => {
    if (!nodes.length) return;
    const step = 44 / target.scale;
    const movement = {ArrowUp:[0,-step], ArrowDown:[0,step], ArrowLeft:[-step,0], ArrowRight:[step,0]};
    if (Object.hasOwn(movement, event.key)) {
      const [dx, dy] = movement[event.key];
      if (event.shiftKey) setCamera({...target, x:target.x+dx, y:target.y+dy});
      else setCamera({...target, yaw:target.yaw+Math.sign(dx)*.18,
        pitch:Math.max(-1.25,Math.min(1.25,target.pitch-Math.sign(dy)*.18))});
    } else if (event.key === '+' || event.key === '=') zoom(1.3);
    else if (event.key === '-') zoom(1/1.3);
    else if (event.key === 'Home') reset();
    else if (event.key === 'Escape') choose(undefined);
    else return;
    event.preventDefault();
  };

  for (const button of zoomButtons) button.onclick = () => {
    const action = button.dataset.graphZoom;
    if (action === 'reset') reset();
    else zoom(action === 'in' ? 1.3 : 1/1.3);
  };
  orbitButton.onclick = () => {
    orbit = !orbit;
    orbitButton.setAttribute('aria-pressed', String(orbit));
    render();
  };
  expandButton.onclick = () => {
    const expanded = host.classList.toggle('constellation-expanded');
    expandButton.setAttribute('aria-pressed', String(expanded));
  };
  const changedMotion = () => {
    orbitButton.disabled = reducedMotion.matches;
    render();
  };
  changedMotion();
  reducedMotion.addEventListener('change', changedMotion);
  new IntersectionObserver(([entry]) => {
    inView = entry.isIntersecting;
    if (inView) render();
  }).observe(canvas);
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) render();
  });
  for (const button of filters) button.onclick = () => {
    const type = button.dataset.linkType;
    if (enabledTypes.has(type)) enabledTypes.delete(type);
    else enabledTypes.add(type);
    refreshLinks();
  };
  select.onchange = () => choose(nodes.find(node => node.id === select.value), true);
  form.onsubmit = event => { event.preventDefault(); load(); };
  form.elements.view.onchange = () => {
    query.disabled = form.elements.view.value === 'entities';
    load();
  };
  resize();
  new ResizeObserver(resize).observe(canvas);
  setCamera(fit, true);
  inspect();
  load();
}
