/* Software-rendered portrait. Both desktop webviews draw the same local geometry. */
(() => {
  const canvas = document.querySelector('#jarvis-face');
  const ctx = canvas.getContext('2d');
  const vertices = jarvisMesh.vertices;
  const faces = jarvisMesh.triangles;
  const yaw = -.24, pitch = .015;
  const cosYaw = Math.cos(yaw), sinYaw = Math.sin(yaw);
  const cosPitch = Math.cos(pitch), sinPitch = Math.sin(pitch);
  const topLip = [78,191,80,81,82,13,312,311,310,415,308];
  const bottomLip = [78,95,88,178,87,14,317,402,318,324,308];
  const lipRing = [...topLip, ...bottomLip.slice(1,-1).reverse()];
  const lowerLip = new Set([84,181,91,146,17,314,405,321,375,...bottomLip.slice(1,-1)]);
  const upperLip = new Set([0,37,39,40,185,267,269,270,409,...topLip.slice(1,-1)]);
  const eyes = [[33,160,158,133,153,144], [362,385,387,263,373,380]];
  let width, height, scale, centerX, centerY;
  let jaw = 0, spread = 0;

  function project([x,y,z]) {
    const side = x * cosYaw + z * sinYaw;
    const depth = z * cosYaw - x * sinYaw;
    const vertical = y * cosPitch - depth * sinPitch;
    const perspective = 64 / (64 - depth);
    return [centerX + side*scale*perspective, centerY - vertical*scale*perspective, depth];
  }
  function path(points, close=true) {
    ctx.beginPath();
    points.forEach(([x,y], i) => i ? ctx.lineTo(x,y) : ctx.moveTo(x,y));
    if (close) ctx.closePath();
  }
  function ellipse(x,y,rx,ry,fill,stroke) {
    ctx.beginPath(); ctx.ellipse(x,y,rx,ry,0,0,Math.PI*2);
    if (fill) { ctx.fillStyle=fill; ctx.fill(); }
    if (stroke) {ctx.strokeStyle=stroke; ctx.stroke();}
  }
  function pose([x,y,z], index) {
    const jawWeight = Math.min(1, Math.max(0, (-y-3.85)/2.4));
    const lip = Math.max(0, 1 - Math.abs(x)/2.8);
    const stretch = Math.max(0, 1 - Math.abs(y+4.3)/1.5) * (Math.abs(x)<3.1 ? 1 : 0);
    let shift = -.52 * jaw * jawWeight;
    if (lowerLip.has(index)) shift += lip*(.46 - 1.2*jaw);
    if (upperLip.has(index)) shift += lip*(.10*jaw);
    return [x*(1 + stretch*(spread*.095 - jaw*.046)), y+shift, z + lip*stretch*jaw*.18];
  }
  function normal(a,b,c) {
    const ux=b[0]-a[0], uy=b[1]-a[1], uz=b[2]-a[2];
    const vx=c[0]-a[0], vy=c[1]-a[1], vz=c[2]-a[2];
    const x=uy*vz-uz*vy, y=uz*vx-ux*vz, z=ux*vy-uy*vx;
    const length=Math.hypot(x,y,z)||1;
    return [x/length,y/length,z/length];
  }
  function faceColor(n) {
    const key = Math.max(0, -.53*n[0] + .57*n[1] + .63*n[2]);
    const rim = Math.max(0, .94*n[0] + .12*n[1] + .10*n[2]) ** 2;
    const colors = [14 + 57*key + 30*rim, 26 + 87*key + 36*rim, 49 + 108*key + 57*rim];
    return 'rgb(' + colors.map(Math.round).join(',') + ')';
  }
  function shell() {
    // Cranial shell, articulated neck and collar are behind the facial surface.
    const mid=project([0,1.65,-2.8]);
    const g=ctx.createRadialGradient(mid[0]-3*scale,mid[1]-5*scale,1,mid[0],mid[1],10*scale);
    g.addColorStop(0,'#203e68'); g.addColorStop(.62,'#152743'); g.addColorStop(1,'#0b152b');
    ellipse(mid[0],mid[1],7.38*scale,7.45*scale,g,'#5684bc76');
    for (const side of [-1,1]) {
      const e=project([side*7.48,.05,-1.6]);
      ellipse(e[0],e[1],.69*scale,2.12*scale,'#1c3154','#6799d0');
      ellipse(e[0],e[1],.30*scale,1.28*scale,'#0d1b35','#426898');
    }
    const collar=[[-8,-14,-2],[-4.3,-12,-2],[-3.3,-10,-2],[-3.2,-6,-2],
      [3.2,-6,-2],[3.3,-10,-2],[4.3,-12,-2],[8,-14,-2]];
    path(collar.map(project)); ctx.fillStyle='#111e38';ctx.fill();
    for (let i=0;i<9;i++) {
      const y=-8-i*.55, w=3.25+Math.max(0,-y-10)*.35;
      path([[-w,y,-1],[-.9,y-.85,1.4],[1.0,y-.85,1.4],[w,y,-1]].map(project),false);
      ctx.strokeStyle=i%3===0?'#5d8bb7':'#36577e';ctx.lineWidth=1;ctx.stroke();
    }
  }
  function render() {
    if (!width || !height) return;
    ctx.save();
    ctx.clearRect(0,0,width,height);
    shell();
    const posed=vertices.map(pose), view=posed.map(project);
    const sorted=faces.map(ids=>({ids, z:ids.reduce((s,i)=>s+view[i][2],0)})).sort((a,b)=>a.z-b.z);
    for (const {ids:[a,b,c]} of sorted) {
      const n=normal(posed[a],posed[b],posed[c]);
      if (n[2]*cosYaw-n[0]*sinYaw<-.05) continue;
      path([view[a],view[b],view[c]]);
      ctx.fillStyle = faceColor(n);
      ctx.fill();
      const contour = Math.abs(posed[a][0]) > 4.8 || posed[a][1] > 4.6;
      ctx.lineWidth = .6;
      ctx.strokeStyle = contour ? '#8cc8f54d' : ctx.fillStyle;
      ctx.stroke();
    }
    for(const ids of eyes) {
      const points=ids.map(i=>view[i]);
      const x=(points[0][0]+points[3][0])/2, y=points.reduce((sum,p)=>sum+p[1],0)/points.length;
      ctx.save();path(points);ctx.clip();ctx.fillStyle='#081427';ctx.fillRect(x-3*scale,y-scale*2,6*scale,scale*4);
      ellipse(x,y,.56*scale,.57*scale,'#5b87ac');
      ellipse(x,y,.28*scale,.32*scale,'#0d1c32');
      ellipse(x-scale*.09,y-scale*.14,.075*scale,.075*scale,'#a9defe');ctx.restore();
      path(points);ctx.strokeStyle='#365679';ctx.lineWidth=.8;ctx.stroke();
    }
    const mouth=lipRing.map(i=>view[i]);
    path(mouth);ctx.fillStyle='#080f24';ctx.fill();
    if(jaw>.15) {
      ctx.save();ctx.clip(); const upper=topLip.map(i=>view[i]);
      path([...upper,...upper.slice().reverse().map(([x,y])=>[x,y+scale*.22*jaw])]);
      ctx.fillStyle='#a3c9ef';ctx.fill();ctx.restore();
    }
    path(topLip.map(i=>view[i]),false);ctx.strokeStyle='#79c6f4';ctx.lineWidth=.8;ctx.stroke();
    ctx.restore();
  }

  function resize() {
    const bounds=canvas.getBoundingClientRect();
    width=bounds.width;height=bounds.height;
    if(!width || !height) return;
    const ratio=Math.min(1.75,window.devicePixelRatio || 1);
    const pixelWidth=Math.round(width*ratio), pixelHeight=Math.round(height*ratio);
    if(canvas.width!==pixelWidth || canvas.height!==pixelHeight) {
      canvas.width=pixelWidth;
      canvas.height=pixelHeight;
    }
    ctx.setTransform(ratio,0,0,ratio,0,0);
    scale=Math.min(width/18,height/25);centerX=width*.515;centerY=height*.42;render();
  }
  new ResizeObserver(resize).observe(canvas);
  function setPose(open, wide) {
    open=Math.max(0,Math.min(1,Number(open)||0));
    wide=open?Math.max(0,Math.min(1,Number(wide)||0)):0;
    if(Math.abs(open-jaw)<.008 && Math.abs(wide-spread)<.018 && !!open===!!jaw) return;
    jaw=open; spread=wide;render();
  }
  window.jarvisFace={setPose};
  resize();
})();
