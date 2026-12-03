/* Textured scan renderer for desktop webviews, including software-only machines. */
function loadPortraitScan(redraw) {
  const unpack=(key,Type)=>new Type(Uint8Array.from(atob(portraitScan[key]),c=>c.charCodeAt(0)).buffer);
  const points=unpack('POSITION',Float32Array), normals=unpack('NORMAL',Float32Array);
  const uv=unpack('TEXCOORD_0',Float32Array), triangles=unpack('indices',Uint16Array);
  const screen=new Float32Array(points.length), lighting=new Float32Array(points.length/3);
  const target=document.createElement('canvas'), pen=target.getContext('2d');
  let pixels,depth,color,relief;
  async function texture(url){
    const picture=new Image();picture.src=url;await picture.decode();
    const tile=document.createElement('canvas');tile.width=tile.height=512;
    const p=tile.getContext('2d',{willReadFrequently:true});
    p.drawImage(picture,0,0,512,512);return p.getImageData(0,0,512,512).data;
  }
  Promise.all([texture(portraitScan.color),texture(portraitScan.normal)]).then(values=>{
    [color,relief]=values;redraw();
  }).catch(()=>{});
  function draw(ctx,width,height,yaw,pitch,jaw,wide) {
    if(!color || !width || !height)return false;
    const w=Math.min(360,Math.ceil(width*(window.devicePixelRatio||1))),h=Math.max(1,Math.round(w*height/width));
    if(target.width!==w || target.height!==h || !pixels){
      target.width=w;target.height=h;pixels=pen.createImageData(w,h);depth=new Float32Array(w*h);
    }
    pixels.data.fill(0);depth.fill(-Infinity);
    const size=Math.min(w/7.7,h/8.1),cy=Math.cos(yaw),sy=Math.sin(yaw),cx=Math.cos(pitch),sx=Math.sin(pitch);
    const round=jaw*(1-wide), open=Math.sqrt(jaw);
    for(let i=0;i<points.length;i+=3){
      let x=points[i],y=points[i+1],z=points[i+2];
      const relative=x+.07, seam=.45+.10*relative*relative;
      const lip=Math.exp(-relative*relative*4.5-(y-seam)**2*10)*Math.max(0,Math.min(1,(z-1.6)*2));
      const lower=Math.max(0,Math.min(1,(seam-y)*13+.5));
      const chin=Math.exp(-relative*relative*1.1-(y+.19)**2*2.4)*Math.max(0,Math.min(1,z-1));
      x+=relative*lip*(wide*.24-round*.32);
      y-=open*(lower*lip*.28+chin*.12);
      y+=open*(1-lower)*lip*.045;
      z+=round*lip*.17-open*chin*.06;
      const front=z*cy-x*sy, k=size*13/(13-front);
      screen[i]=w*.5+(x*cy+z*sy)*k;screen[i+1]=h*.51-(y*cx-front*sx)*k;screen[i+2]=front;
      const nx=normals[i],ny=normals[i+1],nz=normals[i+2];
      lighting[i/3]=.32+.60*Math.max(0,-nx*.52+ny*.45+nz*.71)+.21*(1-Math.abs(nz));
    }
    const out=pixels.data;
    for(let f=0;f<triangles.length;f+=3){
      const a=triangles[f],b=triangles[f+1],c=triangles[f+2],i=a*3,j=b*3,k=c*3;
      const x=screen[i],y=screen[i+1],bx=screen[j]-x,by=screen[j+1]-y,cx=screen[k]-x,cy=screen[k+1]-y;
      const determinant=bx*cy-by*cx;if(determinant>=-.001)continue;
      const xmin=Math.max(0,Math.floor(x+Math.min(0,bx,cx))),xmax=Math.min(w-1,Math.ceil(x+Math.max(0,bx,cx)));
      const ymin=Math.max(0,Math.floor(y+Math.min(0,by,cy))),ymax=Math.min(h-1,Math.ceil(y+Math.max(0,by,cy)));
      for(let py=ymin;py<=ymax;py++)for(let px=xmin;px<=xmax;px++){
        const t=((px+.5-x)*cy-(py+.5-y)*cx)/determinant;
        const v=((py+.5-y)*bx-(px+.5-x)*by)/determinant,s=1-t-v;
        if(Math.min(s,t,v)<-.0001)continue;
        const z=s*screen[i+2]+t*screen[j+2]+v*screen[k+2],p=py*w+px;
        if(z<=depth[p])continue;depth[p]=z;
        const u=(s*uv[a*2]+t*uv[b*2]+v*uv[c*2])*511;
        const texY=(1-s*uv[a*2+1]-t*uv[b*2+1]-v*uv[c*2+1])*511;
        const tx=((texY|0)*512+(u|0))*4;
        const X=s*points[i]+t*points[j]+v*points[k],Y=s*points[i+1]+t*points[j+1]+v*points[k+1];
        const Z=s*points[i+2]+t*points[j+2]+v*points[k+2];
        const detail=(relief[tx+1]-relief[tx])*.09;
        const luminance=(.36*color[tx]+.48*color[tx+1]+.16*color[tx+2]+detail)*(s*lighting[a]+t*lighting[b]+v*lighting[c]);
        const gridDist=Math.min(Math.abs(X*4.8-Math.round(X*4.8)),Math.abs((Y+Z*.12)*4.8-Math.round((Y+Z*.12)*4.8)));
        const grid=Math.max(0,1-gridDist/.09)*(.28+.72*Math.min(1,Math.abs(X)*.8));
        const lipGap=Math.max(0,1-Math.abs(Y-(.45+.10*(X+.07)**2))/.048)*
          Math.max(0,1-((X+.07)/.57)**2)*Math.min(1,jaw*2)*(Z>1.8?1:0);
        const light=luminance*(1-lipGap*.81);
        const tone=s*lighting[a]+t*lighting[b]+v*lighting[c];
        out[p*4]=(light*.52+color[tx]*tone*.35)+grid*15;
        out[p*4+1]=(light*.78+color[tx+1]*tone*.28)+8+grid*40;
        out[p*4+2]=(light*.88+color[tx+2]*tone*.20)+12+grid*38;
        // The scan's diffuse map leaves the eyeball untextured. Shade the iris
        // in atlas coordinates and clip it by the curved eyelid opening.
        const ex=(u/511-(u<256?.426:.572))/.030,ey=(texY/511-.295)/.009;
        if(Math.abs(ex)<1 && Math.abs(ey)<(1-ex*ex)){
          const iris=Math.hypot(ex*2.5,ey*.75), glint=Math.hypot(ex+.13,ey+.36)<.13;
          const shade=iris<.38?.12:iris<1?.32+.11*Math.cos(iris*9):.81;
          out[p*4]=glint?222:shade*134;out[p*4+1]=glint?253:shade*192;out[p*4+2]=glint?254:shade*190;
        }
        out[p*4+3]=255;
      }
    }
    pen.putImageData(pixels,0,0);ctx.drawImage(target,0,0,width,height);return true;
  }
  return draw;
}
